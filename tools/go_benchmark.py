from app.scanner import sandbox


def main():
    source = 'package demo\nimport "crypto/tls"\nvar cfg = tls.Config{InsecureSkipVerify: true}\n'
    findings, errors = sandbox(
        {"bad.go": source, "clean.go": source.replace("true", "false")}, []
    )
    assert not errors and [(x.file, x.line_start, x.cwe) for x in findings] == [
        ("bad.go", 3, "CWE-295")
    ], errors
    print("Go TLS: TP=1 FP=0")


if __name__ == "__main__":
    main()
