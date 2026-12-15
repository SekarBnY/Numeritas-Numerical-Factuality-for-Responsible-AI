
import json
from c2fidelity import Verifier

# Load input data
with open("examples/context_resolved.json", encoding="utf-8") as file:
    request = json.load(file)

# Initialize C2
verifier = Verifier(
    profile="guarded-recovery"
)

# Run verification
result = verifier.verify(**request)

# Display decisions
print("=" * 60)
print("C2 SCIENTIFIC FIDELITY")
print("=" * 60)

print("\nDECISIONS:")
for decision in result.decisions:
    print("Claim  :", decision["quote"])
    print("Action :", decision["action"].upper())
    print("Reason :", decision["reason"])
    print()

print("VERIFIED STATEMENTS:")
for statement in result.verified_statements:
    print(statement["verified_statement"])

print("\nWITHHELD CLAIMS:")
if result.withheld:
    print(result.withheld)
else:
    print("None")

# Save verification report
with open("result_python.json", "w", encoding="utf-8") as file:
    json.dump(
        result.to_dict(),
        file,
        indent=2,
        ensure_ascii=False
    )

print("\nReport saved to result_python.json")
