import base64

from bundle_service import TenantOnboarding, client_from_environment, process_onboarding


def main() -> None:
    pdf_objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 612 792] /Contents 4 0 R >>",
        b"<< /Length 0 >>\nstream\n\nendstream",
    ]
    pdf = bytearray(b"%PDF-1.4\n")
    offsets = [0]
    for number, body in enumerate(pdf_objects, 1):
        offsets.append(len(pdf))
        pdf.extend(f"{number} 0 obj\n".encode() + body + b"\nendobj\n")
    xref = len(pdf)
    pdf.extend(f"xref\n0 {len(pdf_objects) + 1}\n0000000000 65535 f \n".encode())
    pdf.extend(b"".join(f"{offset:010d} 00000 n \n".encode() for offset in offsets[1:]))
    pdf.extend(f"trailer\n<< /Size {len(pdf_objects) + 1} /Root 1 0 R >>\nstartxref\n{xref}\n%%EOF\n".encode())
    demo_pdf = "data:application/pdf;base64," + base64.b64encode(pdf).decode()
    onboarding = TenantOnboarding(
        tenant_id="acme-eu",
        account_id="account-1042",
        document_inputs=[demo_pdf, demo_pdf],
    )
    result = process_onboarding(client_from_environment(), onboarding)
    print({"tenant": result.tenant_id, "account": result.account_id, "queued": True})


if __name__ == "__main__":
    main()
