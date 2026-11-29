"""Load the repository's campus help desk skill and local display rules."""

from pathlib import Path


SKILL_PATH = Path(__file__).resolve().parent / ".agents/skills/campus-help-desk/SKILL.md"


def load_campus_skill():
    """Return evidence and answer guidance from the shared skill file."""
    text = SKILL_PATH.read_text(encoding="utf-8")
    _, evidence_heading, remainder = text.partition("\n## Evidence assessment\n")
    evidence, answer_heading, answer = remainder.partition("\n## Answer generation\n")
    if not evidence_heading or not answer_heading or not evidence.strip() or not answer.strip():
        raise ValueError("campus-help-desk Skill 缺少证据判断或回答生成规则，请检查 SKILL.md。")
    return "\n" + evidence.strip() + "\n", "\n" + answer.strip() + "\n"


def missing_info_note(question):
    """Keep humor outside cited factual claims and out of serious situations."""
    low_stakes = ("自习", "图书馆", "健身", "吃饭", "奶茶", "打印")
    serious = ("急", "安全", "报修", "受伤", "医疗", "丢", "火", "事故", "危险", "报警")
    if any(term in question for term in low_stakes) and not any(term in question for term in serious):
        return "「流放支线」的开荒手册还在更新，这一页等我们补上。"
    return ""
