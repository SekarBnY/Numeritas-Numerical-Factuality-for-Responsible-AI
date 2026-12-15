"""Experimental, schema-configured normalization for flat entity-by-metric tables.

Opt-in wrapper around the frozen Verifier. No model calls, no scoring changes.
Internal columns may be reordered; source coordinates are retained.
Configured aliases and merged spans require human/source review.
"""
import argparse
import copy
import json
import re
import unicodedata
from collections import Counter
from pathlib import Path

from .pipeline import Verifier
from . import _frontend, recovery

FIELDS = ('id', 'kind', 'entity', 'metric', 'condition')
ACTIONS = ('preserve', 'repair', 'abstain', 'unassessed')
# Deliberately narrow: no stripping of ranges, uncertainty, exponents encoded
# as superscript annotations, inequalities, or arbitrary alphabetic units.
SCALAR = re.compile(r'[+\-−]?(?:\d+(?:\.\d+)?|\.\d+)(?:[eE][+\-]?\d+)?\s*%?')
ALLOWED_MARKERS = set('†‡⋆*§¶')


def key(text):
    if not isinstance(text, str):
        raise ValueError('Labels must be strings')
    return ' '.join(unicodedata.normalize('NFC', text).casefold().split())


def read_json(path):
    return json.loads(Path(path).read_text(encoding='utf-8-sig'))


def _validate(request, config):
    if set(request) - {'table', 'summary', 'caption', 'context', 'extraction', 'grounding'}:
        raise ValueError('Unknown request fields; use the original Verifier request format')
    table = request['table']
    if (not isinstance(table, list) or len(table) < 2 or
            not isinstance(table[0], list) or len(table[0]) < 2 or
            not all(isinstance(row, list) and len(row) == len(table[0]) and
                    all(isinstance(v, str) for v in row) for row in table)):
        raise ValueError('Expected a rectangular string table with one header row')
    if not all(isinstance(request.get(k, ''), str) for k in ('summary', 'caption', 'context')):
        raise ValueError('Text fields must be strings')
    if not isinstance(config, dict) or set(config) - {
        'entity_column', 'condition_columns', 'metric_columns', 'metric_aliases', 'condition_aliases', 'numeric_markers', 'merged_cells'
    }:
        raise ValueError('Unknown adapter configuration fields')
    headers = table[0]
    if any(not key(h) for h in headers) or len(set(map(key, headers))) != len(headers):
        raise ValueError('Empty or repeated header labels are unsupported')
    entity = config.get('entity_column', headers[0])
    if not isinstance(entity, str) or entity not in headers:
        raise ValueError('entity_column must match a source header')
    conditions = config.get('condition_columns', [])
    metrics = config.get('metric_columns', [])
    if not isinstance(conditions, list) or not isinstance(metrics, list) or not metrics:
        raise ValueError('Provide condition_columns and nonempty metric_columns lists')
    if any(not isinstance(h, str) or h not in headers or h == entity for h in conditions + metrics):
        raise ValueError('Condition and metric names must match source headers and exclude entity_column')
    if len(set(conditions + metrics)) != len(conditions + metrics):
        raise ValueError('Condition and metric columns must be distinct')
    ext = request['extraction']
    if not isinstance(ext, dict) or not all(isinstance(ext.get(k), list) for k in ('claims', 'links', 'focus')):
        raise ValueError('Extraction must contain claims, links, focus arrays')
    claims = ext['claims']
    if any(not isinstance(c, dict) or any(not isinstance(c.get(f), str) for f in (*FIELDS, 'quote', 'number_text')) or not c['id'] for c in claims):
        raise ValueError('Every claim needs a nonempty string ID and string extraction fields')
    if len({c['id'] for c in claims}) != len(claims):
        raise ValueError('Duplicate claim IDs are unsupported')
    return table, headers, conditions, metrics, entity


def _condition_sources(table, headers, conditions, config):
    """Explicit vertical spans only. Never infer a merge from blank cells."""
    spans = config.get('merged_cells', [])
    if not isinstance(spans, list):
        raise ValueError('merged_cells must be an array of source-reviewed spans')
    sources = {(i, headers.index(h)): i for i in range(1, len(table)) for h in conditions}
    occupied = set()
    for span in spans:
        if not isinstance(span, dict) or set(span) != {'column', 'start_row', 'end_row'}:
            raise ValueError('Each merged span needs column, start_row, end_row')
        h, a, b = span['column'], span['start_row'], span['end_row']
        if not isinstance(h, str) or h not in conditions or type(a) is not int or type(b) is not int or not 1 <= a < b < len(table):
            raise ValueError('Merged spans must cover at least two data rows in a condition column')
        j = headers.index(h)
        cells = {(i,j) for i in range(a,b+1)}
        if cells & occupied or not key(table[a][j]) or any(table[i][j] != '' for i in range(a+1,b+1)):
            raise ValueError('Merged span overlaps, has an empty anchor, or overwrites a nonempty continuation')
        occupied.update(cells)
        for i in range(a,b+1):
            sources[i,j] = a
    return sources


def _alias_map(mapping):
    if not isinstance(mapping, dict):
        raise ValueError('Aliases must be objects')
    result = {}
    for alias, target in mapping.items():
        k = key(alias)
        if not k or k in result:
            raise ValueError('Empty or duplicate alias')
        result[k] = target
    return result


def _marker_map(config, caption):
    markers = config.get('numeric_markers', {})
    if not isinstance(markers, dict):
        raise ValueError('numeric_markers must map marker to literal caption evidence')
    for marker, evidence in markers.items():
        if marker not in ALLOWED_MARKERS or not isinstance(evidence, str) or not evidence.strip() or marker not in evidence or evidence not in caption:
            raise ValueError('Each numeric marker needs explicit verbatim caption evidence')
    return markers


def _strip_numeric_marker(raw, markers):
    text = raw.strip()
    suffix = []
    while text and text[-1] in markers:
        suffix.insert(0, text[-1])
        text = text[:-1].rstrip()
    if suffix and SCALAR.fullmatch(text):
        return text, suffix
    return raw, []


def _resolve(claim, rows, metric_names, metric_aliases, condition_aliases, conditions):
    # The resolver gets only labels; no claim number, quote, or metric cell values.
    assert set(claim) == set(FIELDS)
    cid = claim['id']
    def record(status, reason, **extra):
        return dict(id=cid, status=status, reason=reason, **extra)
    if claim['kind'] != 'direct':
        return record('unresolved', 'Non-direct claim is outside table-cell scope')
    candidates = [r for r in rows if key(r['entity']) == key(claim['entity'])]
    if not candidates:
        return record('unresolved', 'No exact entity label in table')
    metric = key(claim['metric'])
    cols = [j for name, j in metric_names.items() if key(name) == metric]
    alias = metric_aliases.get(metric)
    if alias is not None:
        if cols and cols != [metric_names[alias]]:
            return record('unresolved', 'Conflicting metric alias and exact header')
        cols = [metric_names[alias]]
    if len(cols) != 1:
        return record('unresolved', 'No unique supported metric header')
    condition = key(claim['condition'])
    if condition:
        # A literal condition can match any configured condition field. An explicit
        # alias maps to an AND of source column/value pairs, not to a target number.
        exact = [r for r in candidates if any(key(v) == condition for v in r['conditions'].values())]
        rule = condition_aliases.get(condition)
        if rule is not None:
            aliased = [r for r in candidates if all(key(r['conditions'][h]) == key(v) for h,v in rule.items())]
            if exact and {r['row'] for r in exact} != {r['row'] for r in aliased}:
                return record('unresolved', 'Conflicting exact condition and configured alias')
            candidates = aliased
        else:
            candidates = exact
    if len(candidates) != 1:
        return record('unresolved', 'No unique entity/condition row', candidate_rows=[r['row'] for r in candidates])
    row = candidates[0]
    if row['ambiguous']:
        return record('unresolved', 'Composite row labels collide')
    return record('resolved', 'Unique entity, condition and metric labels (configured aliases if applicable)',
                  row=row['row'], col=cols[0], entity_axis='row')


def adapt(request, config):
    """Return restricted engine request and original-cell provenance, without mutation."""
    table, headers, conditions, metrics, entity = _validate(request, config)
    entity_col = headers.index(entity)
    order = [entity_col] + [j for j in range(len(headers)) if j != entity_col]
    engine_cols = {j: k for k,j in enumerate(order)}
    condition_sources = _condition_sources(table, headers, conditions, config)
    markers = _marker_map(config, request.get('caption', ''))
    ma = _alias_map(config.get('metric_aliases', {}))
    ca = _alias_map(config.get('condition_aliases', {}))
    if any(not isinstance(h, str) or h not in metrics for h in ma.values()):
        raise ValueError('Metric alias target must be a configured metric column')
    for rule in ca.values():
        if not isinstance(rule, dict) or not rule or any(h not in conditions or not isinstance(v, str) or not any(key(r[headers.index(h)]) == key(v) for r in table[1:]) for h,v in rule.items()):
            raise ValueError('Condition alias must refer to literal source condition column/value pairs')
    mi = {h: headers.index(h) for h in metrics}
    rows = []
    for i, row in enumerate(table[1:], 1):
        vals = {h: table[condition_sources[i, headers.index(h)]][headers.index(h)] for h in conditions}
        label = row[entity_col] + (' | [' + '; '.join(f'{h}={v}' for h,v in vals.items()) + ']' if vals else '')
        rows.append(dict(row=i, entity=row[entity_col], conditions=vals, label=label,
                         condition_sources={h: dict(row=condition_sources[i, headers.index(h)], col=headers.index(h)) for h in conditions}))
    # Catch collisions in both frozen engines' normalized label spaces as well.
    keys = [key, _frontend.normlabel2, recovery.labelkey]
    for r in rows:
        r['ambiguous'] = (not key(r['entity']) or any(not key(v) for v in r['conditions'].values()) or
                          any(not fn(r['label']) or sum(fn(a['label']) == fn(r['label']) for a in rows) != 1 for fn in keys))
    # Metric collisions can lead to invalid engine mappings; reject the layout.
    if any(len({fn(h) for h in metrics}) != len(metrics) or any(not fn(h) for h in metrics) for fn in keys):
        raise ValueError('Metric labels collide under engine normalization')
    normalized = [[row[j] for j in order] for row in table]
    cell_ledger = []
    for i,row in enumerate(table):
        for j,raw in enumerate(row):
            value, annotations, change = raw, [], 'unchanged'
            if i and j == entity_col:
                value = rows[i-1]['label']; change = 'composite row label' if value != raw else change
            elif j != entity_col and headers[j] not in metrics:
                # Keep physical columns, but ensure numeric metadata (e.g. token
                # counts) is not eligible as a scientific metric candidate.
                anchor = condition_sources.get((i,j), i)
                value = f'Metadata: {table[anchor][j]}'
                change = ('documented merged condition expanded; metadata excluded from numerical candidates'
                          if anchor != i else 'metadata excluded from numerical candidates')
            elif i and j != entity_col and headers[j] in metrics:
                if rows[i-1]['ambiguous']:
                    value = f'Unresolved row: {raw}'; change = 'ambiguous row excluded from candidates'
                else:
                    value, annotations = _strip_numeric_marker(raw, markers)
                    if annotations: change = 'documented numeric suffix separated'
            normalized[i][engine_cols[j]] = value
            entry = dict(row=i, col=j, engine_row=i, engine_col=engine_cols[j], original=raw, normalized=value,
                         transformation=change, annotations=[dict(marker=m, caption_evidence=markers[m]) for m in annotations])
            if (i,j) in condition_sources and condition_sources[i,j] != i:
                entry['merged_from'] = dict(row=condition_sources[i,j], col=j)
            cell_ledger.append(entry)
    resolutions = [_resolve({f:c[f] for f in FIELDS}, rows, mi, ma, ca, conditions) for c in request['extraction']['claims']]
    for r in resolutions:
        if r['status'] == 'resolved':
            r['engine_row'], r['engine_col'] = r['row'], engine_cols[r['col']]
    resolved = {r['id'] for r in resolutions if r['status'] == 'resolved'}
    adapted = copy.deepcopy(request)
    adapted['table'] = normalized
    adapted['grounding'] = {'mappings': [dict(id=r['id'], row=r['engine_row'], col=r['engine_col'], entity_axis='row', reason=r['reason']) for r in resolutions if r['id'] in resolved], 'focus_mappings': []}
    # No unresolved claims can become numeric anchors via fallback grounding.
    # Keep their spans in the envelope to avoid changing adjacency. Original
    # extraction stays in original_request.json, never overwritten.
    for c in adapted['extraction']['claims']:
        if c['id'] not in resolved:
            c['kind'] = 'other'
    adapted['extraction']['links'] = [l for l in adapted['extraction']['links'] if isinstance(l, dict) and l.get('a') in resolved and l.get('b') in resolved]
    adapted['extraction']['focus'] = [f for f in adapted['extraction']['focus'] if isinstance(f, dict) and f.get('target') in resolved]
    ledger = dict(coordinates='zero-based source row/col; header row 0; engine_row/engine_col identify adapted table',
                  engine_to_source_columns=order,
                  config=copy.deepcopy(config), rows=rows, cells=cell_ledger,
                  claim_resolution=resolutions,
                  note='Explicit schema and aliases require source review. Unresolved claims restricted to non-direct in engine copy; original request unchanged. No claim numbers in resolver.')
    return adapted, ledger


def verify_normalized(request, config, profile='guarded-recovery'):
    adapted, ledger = adapt(request, config)
    engine = Verifier(profile=profile).verify(**adapted).to_dict()
    decisions = {d['claim_id']:d for d in engine['decisions']}
    statements = {d['claim_id']:d for d in engine['verified_statements']}
    resolutions = {r['id']:r for r in ledger['claim_resolution']}
    row_meta = {r['row']:r for r in ledger['rows']}
    cell_meta = {(c['engine_row'],c['engine_col']):c for c in ledger['cells']}
    metric_cols = {ledger['engine_to_source_columns'].index(request['table'][0].index(h)) for h in config['metric_columns']}
    out, emitted = [], []
    for c in request['extraction']['claims']:
        cid = c['id']; r = resolutions[cid]; d = decisions.get(cid)
        action = 'unassessed'; reason = r['reason']; provenance = None
        if r['status'] == 'resolved':
            if not d:
                reason = 'No accepted extraction record from engine'
            elif d.get('action') == 'unassessed':
                reason = d['reason']
            else:
                target = (r['engine_row'], r['engine_col'])
                aligned = d.get('aligned_tuple')
                if not aligned or tuple(aligned[:2]) != target:
                    reason = 'Engine alignment disagrees with adapter mapping'
                else:
                    action, reason = d['action'], d['reason']
                    if action in ('preserve','repair'):
                        s = statements.get(cid); cell = d.get('cell'); coord = tuple(cell[:2]) if cell else None
                        if (not coord or coord not in cell_meta or coord[0] not in row_meta or
                            coord[1] not in metric_cols or row_meta[coord[0]]['ambiguous'] or
                            not s or (s['row'],s['col']) != coord):
                            action, reason = 'unassessed', 'No eligible source-cell statement'
                        elif action == 'preserve' and coord != target:
                            action, reason = 'unassessed', 'Preservation target mismatch'
                        elif row_meta[coord[0]]['conditions'] != row_meta[target[0]]['conditions']:
                            action, reason = 'unassessed', 'Repair changes experimental condition; withheld by adapter'
                        else:
                            provenance = copy.deepcopy(cell_meta[coord]); item = copy.deepcopy(s)
                            item['normalized_source'] = item['raw_source']; item['raw_source'] = provenance['original']
                            item['engine_row'], item['engine_col'] = coord
                            item['row'], item['col'] = provenance['row'], provenance['col']
                            item['source_provenance'] = provenance; emitted.append(item)
        out.append(dict(claim_id=cid, quote=c['quote'], kind=c['kind'], action=action, reason=reason,
                        source_provenance=provenance, engine_action=d.get('action') if d else None))
    counts = Counter(d['action'] for d in out)
    report = dict(profile=profile, decisions=out, counts={a:counts[a] for a in ACTIONS},
                  verified_statements=emitted, withheld=[d for d in out if d['action'] not in ('preserve','repair')],
                  verified_summary=' '.join(s['verified_statement'] for s in emitted),
                  note='Experimental adapter-filtered report; not independent evaluation. Raw engine output separate. Only direct table-cell claims assessed.')
    return dict(original_request=copy.deepcopy(request), adapted_input=adapted, provenance_ledger=ledger,
                engine_verification=engine, normalized_verification=report)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('--input', required=True, type=Path)
    p.add_argument('--config', required=True, type=Path)
    p.add_argument('--out', required=True, type=Path)
    p.add_argument('--profile', choices=('v3','guarded-recovery'), default='guarded-recovery')
    args=p.parse_args()
    if args.out.exists(): p.error('Output directory already exists; choose a new path')
    results=verify_normalized(read_json(args.input), read_json(args.config), args.profile)
    args.out.mkdir(parents=True, exist_ok=False)
    for name, data in results.items():
        (args.out / f'{name}.json').write_text(json.dumps(data,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(results['normalized_verification']['counts']))
    print('Output:',args.out)


if __name__ == '__main__':
    main()
