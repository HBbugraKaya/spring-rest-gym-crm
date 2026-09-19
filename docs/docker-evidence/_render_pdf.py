from __future__ import annotations

import json
import re
import textwrap
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parents[2]
EVIDENCE = Path(__file__).resolve().parent
SHOTS = EVIDENCE / "shots"
PDF_PATH = EVIDENCE / "GymCRM-Docker-SubTasks-Evidence.pdf"

BG = (13, 17, 23)
HEADER = (22, 27, 34)
BORDER = (48, 54, 61)
TITLE = (230, 237, 243)
TEXT = (201, 209, 217)
PROMPT = (63, 185, 80)
MUTED = (139, 148, 158)
DOT_RED = (255, 95, 86)
DOT_YELLOW = (255, 189, 46)
DOT_GREEN = (39, 201, 63)

FONT_PATH = Path(r"C:\Windows\Fonts\consola.ttf")
FONT_BOLD_PATH = Path(r"C:\Windows\Fonts\consolab.ttf")
FONT_SIZE = 17
LINE_H = 26
PAD_X = 32
PAD_Y = 22
HEADER_H = 52
WIDTH = 1920
HEIGHT = 1080
MAX_COLS = 148


def load_font(path: Path, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(str(path), size)


FONT = load_font(FONT_PATH, FONT_SIZE)
FONT_BOLD = load_font(FONT_BOLD_PATH if FONT_BOLD_PATH.exists() else FONT_PATH, 20)
FONT_SMALL = load_font(FONT_PATH, 15)


def read_text(path: Path) -> str:
    data = path.read_bytes()
    if data.startswith(b"\xff\xfe") or data.startswith(b"\xfe\xff"):
        return data.decode("utf-16")
    for enc in ("utf-8-sig", "utf-8", "cp1252"):
        try:
            return data.decode(enc)
        except UnicodeDecodeError:
            continue
    return data.decode("utf-8", errors="replace")


def clean_ps(text: str) -> str:
    text = text.replace("\x00", "")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = text.replace("\ufeff", "")
    text = text.replace("ÔÇĞ", "...")
    text = text.replace("\u2026", "...")
    text = text.replace("\u2014", "-").replace("\u2013", "-")
    lines = []
    for line in text.split("\n"):
        stripped = line.strip()
        if line.startswith("docker :  "):
            lines.append(line[len("docker :  ") :])
            continue
        if stripped.startswith("At C:\\"):
            continue
        if stripped.startswith("+ CategoryInfo"):
            continue
        if stripped.startswith("+ FullyQualifiedErrorId"):
            continue
        if stripped.startswith("+ docker compose"):
            continue
        if stripped.startswith("+ ~~~"):
            continue
        if stripped.startswith("+ ~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~~"):
            continue
        lines.append(line)
    return "\n".join(lines).strip("\n")


def pretty_json(raw: str) -> str:
    raw = raw.strip()
    try:
        return json.dumps(json.loads(raw), indent=2)
    except json.JSONDecodeError:
        return raw


def wrap_lines(text: str, width: int = MAX_COLS) -> list[str]:
    out: list[str] = []
    for line in text.split("\n"):
        if line == "":
            out.append("")
            continue
        if len(line) <= width:
            out.append(line)
            continue
        indent = re.match(r"\s*", line).group(0)
        wrapped = textwrap.wrap(
            line,
            width=width,
            subsequent_indent=indent + "  ",
            break_long_words=True,
            break_on_hyphens=False,
        )
        out.extend(wrapped or [line])
    return out


def session(command: str, body: str) -> str:
    return f"$ {command}\n{body.rstrip()}\n"


def render_pages(title: str, body: str) -> list[Image.Image]:
    lines = wrap_lines(body.rstrip() + "\n")
    usable = HEIGHT - HEADER_H - PAD_Y * 2
    per_page = max(1, usable // LINE_H)
    chunks = [lines[i : i + per_page] for i in range(0, len(lines), per_page)] or [[]]
    pages: list[Image.Image] = []
    total = len(chunks)
    for index, chunk in enumerate(chunks, start=1):
        heading = title if total == 1 else f"{title}  ({index}/{total})"
        img = Image.new("RGB", (WIDTH, HEIGHT), BG)
        draw = ImageDraw.Draw(img)
        draw.rectangle((0, 0, WIDTH, HEADER_H), fill=HEADER)
        draw.rectangle((0, 0, WIDTH - 1, HEIGHT - 1), outline=BORDER)
        for x, color in ((28, DOT_RED), (52, DOT_YELLOW), (76, DOT_GREEN)):
            draw.ellipse((x, 18, x + 14, 32), fill=color)
        draw.text((110, 14), heading, font=FONT_BOLD, fill=TITLE)
        y = HEADER_H + PAD_Y
        for line in chunk:
            color = TEXT
            if line.startswith("$ ") or line.startswith("# "):
                color = PROMPT
            elif line.startswith("===") or line.startswith("---"):
                color = MUTED
            draw.text((PAD_X, y), line, font=FONT, fill=color)
            y += LINE_H
        pages.append(img)
    return pages


def extract_lines(text: str, predicates) -> str:
    kept = []
    for line in text.split("\n"):
        if any(pred(line) for pred in predicates):
            kept.append(line)
    return "\n".join(kept)


def startup_excerpt(text: str, extra_needles: tuple[str, ...] = ()) -> str:
    needles = (
        "Spring Boot",
        "profile is active",
        "HikariPool",
        "PgConnection",
        "Database version",
        "Tomcat started",
        "Started GymCrm",
        "Started TraineeReport",
        "Apache ActiveMQ",
        "MemoryPersistenceAdapter",
    ) + extra_needles
    lines = []
    banner = []
    in_banner = False
    for line in text.split("\n"):
        if line.startswith("  .   ____") or line.startswith(" :: Spring Boot"):
            in_banner = True
        if in_banner:
            banner.append(line)
            if "Spring Boot" in line:
                in_banner = False
            continue
        if any(n in line for n in needles):
            lines.append(line)
    body = "\n".join(banner + [""] + lines).strip()
    return body


def health_block(label: str, raw: str) -> str:
    return f"{label}\n{pretty_json(raw)}\n"


def main() -> None:
    SHOTS.mkdir(parents=True, exist_ok=True)

    dockerfile_main = read_text(ROOT / "Dockerfile")
    dockerfile_report = read_text(ROOT / "report-service" / "Dockerfile")
    compose_disabled = read_text(ROOT / "docker-compose.disabled.yml")
    compose_enabled = read_text(ROOT / "docker-compose.yml")

    build = clean_ps(read_text(EVIDENCE / "raw" / "01-build-disabled.txt"))
    build_tail = "\n".join(build.split("\n")[-28:])

    up_disabled = clean_ps(read_text(EVIDENCE / "raw" / "03-up-disabled.txt"))
    ps_disabled = clean_ps(read_text(EVIDENCE / "raw" / "04-ps-disabled.txt"))
    health_disabled = clean_ps(read_text(EVIDENCE / "raw" / "05-health-disabled.txt"))
    logs_main_disabled = clean_ps(read_text(EVIDENCE / "raw" / "08-logs-main-disabled.txt"))
    logs_report_disabled = clean_ps(read_text(EVIDENCE / "raw" / "09-logs-report-disabled.txt"))
    exec_main_disabled = clean_ps(read_text(EVIDENCE / "raw" / "10-exec-main.txt"))
    exec_report_disabled = clean_ps(read_text(EVIDENCE / "raw" / "11-exec-report.txt"))
    down = clean_ps(read_text(EVIDENCE / "raw" / "12-down.txt"))
    up_enabled = clean_ps(read_text(EVIDENCE / "raw" / "13-up-enabled.txt"))
    up_enabled_tail = "\n".join(up_enabled.split("\n")[-28:])

    images = clean_ps(read_text(EVIDENCE / "raw-live" / "images.txt"))
    ps_enabled = clean_ps(read_text(EVIDENCE / "raw-live" / "ps.txt"))
    networks = clean_ps(read_text(EVIDENCE / "raw-live" / "networks.txt"))
    network_inspect = clean_ps(read_text(EVIDENCE / "raw-live" / "network-inspect.txt"))
    health_main = pretty_json(read_text(EVIDENCE / "raw-live" / "health-main.txt"))
    health_report = pretty_json(read_text(EVIDENCE / "raw-live" / "health-report.txt"))
    exec_main = clean_ps(read_text(EVIDENCE / "raw-live" / "exec-main.txt"))
    exec_report = clean_ps(read_text(EVIDENCE / "raw-live" / "exec-report.txt"))
    logs_main_enabled = startup_excerpt(clean_ps(read_text(EVIDENCE / "raw-live" / "logs-main-full.txt")))
    logs_report_enabled = startup_excerpt(clean_ps(read_text(EVIDENCE / "raw-live" / "logs-report-full.txt")))

    disabled_parts = {}
    for line in health_disabled.split("\n"):
        if "=" in line and not line.startswith("ok="):
            key, value = line.split("=", 1)
            disabled_parts[key] = pretty_json(value)

    def split_exec(raw: str) -> tuple[str, str]:
        parts = raw.strip().split("\n", 1)
        host = parts[0].strip()
        rest = parts[1].strip() if len(parts) > 1 else ""
        if rest.startswith("{"):
            return host, pretty_json(rest)
        if "---\n" in rest:
            before, json_part = rest.split("---\n", 1)
            return host + "\n" + before.strip(), pretty_json(json_part)
        if "\n{" in rest:
            before, json_part = rest.split("\n{", 1)
            return host + "\n" + before, pretty_json("{" + json_part)
        return host, rest

    disabled_main_host, disabled_main_health = split_exec(exec_main_disabled)
    disabled_report_host, disabled_report_health = split_exec(exec_report_disabled)
    enabled_main_host, enabled_main_health = split_exec(exec_main)
    enabled_report_host, enabled_report_health = split_exec(exec_report)

    pages = [
        (
            "01  Dockerfile  gym-crm-main",
            session("type Dockerfile", dockerfile_main),
        ),
        (
            "02  Dockerfile  gym-crm-report",
            session("type report-service\\Dockerfile", dockerfile_report),
        ),
        (
            "03  docker-compose.disabled.yml",
            session("type docker-compose.disabled.yml", compose_disabled),
        ),
        (
            "04  docker compose build",
            session(
                "docker compose -f docker-compose.disabled.yml build",
                build_tail,
            ),
        ),
        (
            "05  docker images",
            session("docker images", images),
        ),
        (
            "06  docker compose up  (integrations disabled)",
            session(
                "docker compose -f docker-compose.disabled.yml up -d",
                up_disabled,
            ),
        ),
        (
            "07  docker compose ps  (integrations disabled)",
            session(
                "docker compose -f docker-compose.disabled.yml ps",
                ps_disabled,
            ),
        ),
        (
            "08  health  (H2 + local profile)",
            session(
                "curl.exe -s http://localhost:8080/actuator/health; curl.exe -s http://localhost:8092/actuator/health",
                "\n".join(
                    [
                        health_block("main", disabled_parts.get("main", "{}")),
                        health_block("report", disabled_parts.get("report", "{}")),
                    ]
                ),
            ),
        ),
        (
            "09  docker logs gym-crm-main  (disabled)",
            session(
                "docker logs gym-crm-main",
                startup_excerpt(logs_main_disabled) or logs_main_disabled[:2500],
            ),
        ),
        (
            "10  docker logs gym-crm-report  (disabled)",
            session(
                "docker logs gym-crm-report",
                startup_excerpt(logs_report_disabled) or logs_report_disabled[:2500],
            ),
        ),
        (
            "11  docker exec gym-crm-main  (disabled)",
            session(
                "docker exec -it gym-crm-main sh",
                f"# hostname\n{disabled_main_host}\n# curl -s http://localhost:8080/actuator/health\n{disabled_main_health}",
            ),
        ),
        (
            "12  docker exec gym-crm-report  (disabled)",
            session(
                "docker exec -it gym-crm-report sh",
                f"# hostname\n{disabled_report_host}\n# curl -s http://localhost:8092/actuator/health\n{disabled_report_health}",
            ),
        ),
        (
            "13  docker compose down  (disabled stack)",
            session(
                "docker compose -f docker-compose.disabled.yml down",
                down,
            ),
        ),
        (
            "14  docker-compose.yml  (DB + queue + network)",
            session("type docker-compose.yml", compose_enabled),
        ),
        (
            "15  docker compose up  (integrations enabled)",
            session(
                "docker compose -f docker-compose.yml up -d",
                up_enabled_tail,
            ),
        ),
        (
            "16  docker ps  (Postgres + ActiveMQ + apps)",
            session("docker ps", ps_enabled),
        ),
        (
            "17  health  (PostgreSQL + ActiveMQ + dev)",
            session(
                "curl.exe -s http://localhost:8080/actuator/health; curl.exe -s http://localhost:8092/actuator/health",
                health_block("main", health_main) + "\n" + health_block("report", health_report),
            ),
        ),
        (
            "18  docker network",
            session(
                "docker network ls; docker network inspect gym-crm-net",
                networks + "\n\n" + network_inspect,
            ),
        ),
        (
            "19  docker logs gym-crm-main  (enabled)",
            session("docker logs gym-crm-main", logs_main_enabled),
        ),
        (
            "20  docker logs gym-crm-report  (enabled)",
            session("docker logs gym-crm-report", logs_report_enabled),
        ),
        (
            "21  docker exec gym-crm-main  (enabled)",
            session(
                "docker exec -it gym-crm-main sh",
                f"# hostname\n# pwd\n# ls -la /app\n{enabled_main_host}\n# curl -s http://localhost:8080/actuator/health\n{enabled_main_health}",
            ),
        ),
        (
            "22  docker exec gym-crm-report  (enabled)",
            session(
                "docker exec -it gym-crm-report sh",
                f"# hostname\n# pwd\n# ls -la /app\n{enabled_report_host}\n# curl -s http://localhost:8092/actuator/health\n{enabled_report_health}",
            ),
        ),
    ]

    images_out: list[Image.Image] = []
    shot_index = 1
    for title, body in pages:
        for img in render_pages(title, body):
            path = SHOTS / f"{shot_index:02d}.png"
            img.save(path, "PNG")
            images_out.append(img.convert("RGB"))
            print(f"wrote {path.name}  {img.size[0]}x{img.size[1]}  {title}")
            shot_index += 1

    for old in SHOTS.glob("*.png"):
        n = int(old.stem)
        if n >= shot_index:
            old.unlink()
            print(f"removed leftover {old.name}")

    first, rest = images_out[0], images_out[1:]
    first.save(PDF_PATH, save_all=True, append_images=rest, resolution=110)
    print(f"pdf {PDF_PATH}  pages={len(images_out)}  size={PDF_PATH.stat().st_size}")


if __name__ == "__main__":
    main()
