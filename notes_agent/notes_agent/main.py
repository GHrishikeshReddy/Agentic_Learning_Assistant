"""
CLI entry point for the Notes Generator Agent.

Usage:
    python main.py "first law of thermodynamics"
    python main.py            # will prompt interactively
"""
import sys
from notes_agent.notes_agent.agent.graph import build_graph


def run(subtopic: str):
    app = build_graph()
    print(f"\nGenerating grounded notes for: '{subtopic}'\n" + "-" * 50)

    final_state = app.invoke({"subtopic": subtopic})

    status = final_state.get("status")
    output_path = final_state.get("output_path")

    if status == "insufficient_data":
        print("Could not generate reliably grounded notes.")
        print(f"Reason: {final_state.get('error')}")
        print(f"Details written to: {output_path}")
        return

    report = final_state.get("grounding_report", {})
    print(f"Notes generated -> {output_path}")
    if report:
        print(
            f"Grounding check: {report.get('grounded_lines', 0)}/{report.get('total_lines', 0)} "
            f"lines kept ({report.get('grounding_ratio', 0) * 100:.0f}% grounded)."
        )
        if report.get("dropped_lines"):
            print(f"Dropped {len(report['dropped_lines'])} ungrounded line(s) automatically.")

    print("\n" + "=" * 50)
    return final_state.get("final_notes", "")
    #return output_path


# if __name__ == "__main__":
#     if len(sys.argv) > 1:
#         topic = " ".join(sys.argv[1:])
#     else:
#         topic = input("Enter a subtopic to generate notes for: ").strip()

#     if not topic:
#         print("No subtopic provided. Exiting.")
#         sys.exit(1)

#     run(topic)
