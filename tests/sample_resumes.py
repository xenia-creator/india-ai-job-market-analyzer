"""Two fictional sample resumes, rendered as minimal PDFs in memory for tests."""

ML_ENGINEER = [
    "Sample Candidate A - Machine Learning Engineer",
    "Experience: 3 years building ML models for text classification.",
    "Skills: Python, PyTorch, Deep Learning, NLP, Machine Learning, SQL, Docker,",
    "Hugging Face transformers, scikit-learn, Git.",
]

DATA_ANALYST = [
    "Sample Candidate B - Data Analyst",
    "Built weekly sales dashboards for regional managers.",
    "Skills: SQL, Excel, Power BI, Tableau, Data Visualization, Statistics,",
    "Data Analysis, Python (pandas).",
]


def make_pdf(lines: list[str]) -> bytes:
    """A one-page PDF with the given lines in Helvetica (valid xref, no dependencies)."""
    text_ops = (
        "BT /F1 11 Tf 50 760 Td 14 TL "
        + " ".join(
            "(" + line.replace("\\", "\\\\").replace("(", "\\(").replace(")", "\\)") + ") '"
            for line in lines
        )
        + " ET"
    )
    stream = text_ops.encode("latin-1")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] "
        b"/Resources << /Font << /F1 4 0 R >> >> /Contents 5 0 R >>",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n" + stream + b"\nendstream",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for number, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{number} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n0000000000 65535 f \n".encode()
    out += b"".join(f"{o:010d} 00000 n \n".encode() for o in offsets)
    out += (
        f"trailer\n<< /Size {len(objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode()
    )
    return bytes(out)
