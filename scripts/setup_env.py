"""Create .env from .env.example with random secrets. An existing .env is never changed."""

import secrets

import _paths


def main() -> None:
    target = _paths.ROOT / ".env"
    if target.exists():
        print(".env already exists; nothing changed.")
        return
    lines = []
    for line in (_paths.ROOT / ".env.example").read_text(encoding="utf-8").splitlines():
        name = line.split("=", 1)[0]
        if "=CHANGE_ME" in line:
            # Hex, so the value is safe inside a database URL.
            value = secrets.token_hex(6 if name == "DEMO_PASSWORD" else 32)
            line = line.replace("CHANGE_ME", value, 1)
        lines.append(line)
    target.write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print("Created .env. Add ANTHROPIC_API_KEY to use Claude.")
    print("The demo sign-in password is DEMO_PASSWORD in that file.")


if __name__ == "__main__":
    main()
