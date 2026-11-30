"""Generate the synthetic sample resumes (PDF + DOCX) and JDs. All people are fictional.

uv run python samples/make_samples.py
"""

from pathlib import Path

import docx
import pymupdf

HERE = Path(__file__).resolve().parent

RESUMES = {
    "intern": """Asha Verma (fictional)
B.Tech Computer Science, final year
Skills: Python, Java, SQL, Git, OOP, Hashing
Project: Library Tracker (Python, SQL) - a CLI to issue and return books with a SQLite database.
Project: Campus Chat (Java, Networking) - socket-based chat for the hostel network.
Coursework: data structures, operating systems, DBMS, computer networks.""",
    "sde1": """Rohan Iyer (fictional)
Software Engineer, 1.5 years, a payments startup
Skills: Python, Postgres, Redis, Docker, Git, Testing, REST
Project: Checkout API (Python, Postgres, REST) - built the cart and order endpoints; p95 under 120 ms.
Project: Receipt Cache (Redis, Caching) - cached receipts with a 5 minute TTL, cut DB reads by 60%.
Wrote integration tests with pytest and mocked the payment gateway.""",
    "sde2": """Meera Nair (fictional)
Senior Software Engineer, 4 years, a logistics company
Skills: Go, Kafka, Postgres, Kubernetes, Redis, AWS, Concurrency
Project: Shipment Events (Go, Kafka, Concurrency) - ingestion at 20k events/s with idempotent consumers.
Project: Route Planner (Postgres, Redis, Caching) - sharded by region; fixed a cache stampede after deploys.
Led incident reviews; owned on-call for the tracking platform.""",
}

JDS = {
    "jd_intern": """Software Engineering Intern
We are looking for a software engineering intern to join our platform team for six months.
You will write Python services, query SQL databases, use Git every day and learn testing.
Fundamentals matter: OOP, hashing, networking basics and clear communication.""",
    "jd_sde1": """Backend Software Engineer (SDE-1)
Build and run REST APIs in Python on Postgres. Use Redis for caching and Docker for deploys.
You will write tests, debug production issues with the team and design one API end to end.
Experience: 0-2 years. Git and code review are part of the daily workflow.""",
    "jd_sde2": """Senior Backend Engineer (SDE-2)
Own event-driven services in Go with Kafka and Postgres on Kubernetes in AWS.
You will design for concurrency and scale, lead incident reviews, tune Redis caching and
mentor engineers. Experience: 2-5 years running production systems with on-call duty.""",
    "jd_nurse": """Registered Nurse, Night Shift
A community hospital seeks a registered nurse for the night shift on the medical ward.
Duties include patient assessment, medication administration, charting and family support.
A valid nursing licence and two years of ward experience are required.""",
}


def write_pdf(path: Path, text: str) -> None:
    pdf = pymupdf.open()  # type: ignore[no-untyped-call]
    page = pdf.new_page()
    page.insert_textbox(pymupdf.Rect(50, 50, 550, 800), text, fontsize=11)
    pdf.save(path)


def write_docx(path: Path, text: str) -> None:
    d = docx.Document()
    for line in text.splitlines():
        d.add_paragraph(line)
    d.save(str(path))


def main() -> None:
    for level, text in RESUMES.items():
        write_pdf(HERE / f"resume_{level}.pdf", text)
        write_docx(HERE / f"resume_{level}.docx", text)
    for name, text in JDS.items():
        (HERE / f"{name}.txt").write_text(text + "\n", encoding="utf-8")
    print(f"wrote {2 * len(RESUMES)} resumes and {len(JDS)} JDs to {HERE}")


if __name__ == "__main__":
    main()
