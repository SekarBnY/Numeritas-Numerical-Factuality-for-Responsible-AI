"""Check reconstructed numerical findings against authoritative engine ledgers.

This compares already executed reports for the SAME source table and profile.
It neither extracts claims nor establishes completeness of LLM extraction.
"""
from collections import Counter


def _ledger(report, final=False):
    if not isinstance(report, dict):
        raise ValueError('Expected an authoritative verification report object')
    for key in ('decisions', 'verified_statements', 'withheld'):
        if not isinstance(report.get(key), list):
            raise ValueError(f'Missing report array: {key}')
    if report.get('profile') not in ('v3', 'guarded-recovery'):
        raise ValueError('Missing or unsupported profile')
    decisions = {}
    for d in report['decisions']:
        cid = d['claim_id']
        if not isinstance(cid, str) or not cid or cid in decisions:
            raise ValueError('Invalid or duplicate decision ID')
        if d['action'] not in ('preserve', 'repair', 'abstain', 'unassessed'):
            raise ValueError('Unknown decision action')
        decisions[cid] = d['action']
    statements = {}
    for s in report['verified_statements']:
        cid = s['claim_id']
        if cid in statements or s['action'] not in ('preserve', 'repair') or decisions.get(cid) != s['action']:
            raise ValueError('Ledger statement lacks a unique matching successful decision')
        if any(type(s[k]) is not int or s[k] < 0 for k in ('row', 'col')):
            raise ValueError('Invalid physical source coordinates')
        if not isinstance(s['verified_statement'], str) or not s['verified_statement'].strip() or not isinstance(s['raw_source'], str):
            raise ValueError('Invalid emitted statement or raw source')
        statements[cid] = (s['row'], s['col'], s['raw_source'], s['verified_statement'])
    issues = []
    if final:
        if report['withheld'] or report.get('rejected_proposals'):
            issues.append('Final report contains withheld or rejected proposals')
        if any(a != 'preserve' for a in decisions.values()):
            issues.append('Every final extracted decision must be preserve')
        if set(decisions) != set(statements):
            issues.append('Final decisions and emitted statements do not correspond one-to-one')
    return Counter(statements.values()), issues


def check_summary(original, final):
    """Exact multiset comparison of source facts; never match by number alone."""
    expected, _ = _ledger(original)
    actual, issues = _ledger(final, final=True)
    if original['profile'] != final['profile']:
        issues.append('Original and final reports use different profiles')
    # Normalized and original reports must not be mixed.
    if ('counts' in original) != ('counts' in final):
        issues.append('Original and final reports use different report routes')
    missing, extra = expected - actual, actual - expected
    if missing:
        issues.append('Original emitted facts missing from final extraction')
    if extra:
        issues.append('New or duplicated source facts in final extraction')
    if not expected:
        issues.append('No original emitted numerical facts to certify')
    def rows(counter):
        return [dict(row=k[0], col=k[1], raw_source=k[2], verified_statement=k[3], count=n)
                for k, n in sorted(counter.items())]
    return dict(passed=not issues, expected_emissions=sum(expected.values()),
                final_emissions=sum(actual.values()), missing=rows(missing), extra=rows(extra),
                issues=issues,
                note='Checks extracted emitted facts only; same literal table/config must be used. Does not certify extraction completeness, prose, or author intent.')
