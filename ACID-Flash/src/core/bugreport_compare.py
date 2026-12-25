"""Offline comparison of two previously inspected Android bugreports."""
from __future__ import annotations

from dataclasses import dataclass

from src.core.bugreport_inspector import BugreportReport


@dataclass(frozen=True)
class BugreportDelta:
    label: str
    before: int
    after: int

    @property
    def delta(self) -> int:
        return self.after - self.before


@dataclass(frozen=True)
class BugreportComparison:
    before_name: str
    after_name: str
    metadata_changes: tuple[tuple[str, str, str], ...]
    issue_deltas: tuple[BugreportDelta, ...]
    added_sections: tuple[str, ...]
    removed_sections: tuple[str, ...]
    identity_mismatch: bool

    @property
    def changed_metadata_count(self) -> int:
        return len(self.metadata_changes)

    @property
    def changed_issue_categories(self) -> int:
        return sum(item.delta != 0 for item in self.issue_deltas)

    def render_text(self) -> str:
        lines = [
            "ACID FLASH | POROVNÁNÍ ANDROID BUGREPORTŮ",
            "=" * 72,
            f"Výchozí stav: {self.before_name}",
            f"Porovnávaný stav: {self.after_name}",
            "",
        ]
        if self.identity_mismatch:
            lines.extend([
                "UPOZORNĚNÍ: Identita zařízení se mezi reporty liší nebo ji nelze spolehlivě ověřit.",
                "Srovnání ber jako orientační; nejprve potvrď, že oba reporty patří stejnému zařízení.",
                "",
            ])
        lines.append("ZMĚNY METADAT ZAŘÍZENÍ / BUILDU:")
        if self.metadata_changes:
            lines.extend(f"- {label}: {before}  →  {after}" for label, before, after in self.metadata_changes)
        else:
            lines.append("- Žádná rozpoznaná změna.")

        lines.extend(["", "ZMĚNY HEURISTICKÝCH POČTŮ UDÁLOSTÍ:"])
        for item in self.issue_deltas:
            delta = item.delta
            change = f"{delta:+d}" if delta else "0"
            lines.append(f"- {item.label}: {item.before} → {item.after} ({change})")
        if not self.issue_deltas:
            lines.append("- Kategorie událostí nebyly k dispozici.")

        lines.extend(["", "DIAGNOSTICKÉ SEKCE:"])
        lines.append("Přibyly: " + (", ".join(self.added_sections) if self.added_sections else "žádné"))
        lines.append("Zmizely: " + (", ".join(self.removed_sections) if self.removed_sections else "žádné"))
        lines.extend([
            "",
            "Interpretace: kladný rozdíl znamená více rozpoznaných výskytů v druhém reportu; záporný méně.",
            "Počty jsou heuristické a mohou obsahovat opakované řádky. Nejde o potvrzení příčiny ani o měření závažnosti.",
            "Porovnání je pouze lokální a read-only; původní archivy nebyly změněny.",
        ])
        return "\n".join(lines)


def compare_bugreports(before: BugreportReport, after: BugreportReport) -> BugreportComparison:
    """Compare metadata, detected event counts and section presence of two reports."""
    if not isinstance(before, BugreportReport) or not isinstance(after, BugreportReport):
        raise TypeError("Porovnat lze pouze dva ověřené BugreportReport objekty.")

    before_metadata = dict(before.metadata)
    after_metadata = dict(after.metadata)
    metadata_changes = tuple(
        (label, before_metadata.get(label, "Nezjištěno"), after_metadata.get(label, "Nezjištěno"))
        for label in dict.fromkeys((*before_metadata.keys(), *after_metadata.keys()))
        if before_metadata.get(label, "Nezjištěno") != after_metadata.get(label, "Nezjištěno")
    )

    identity_fields = ("Model", "Výrobce", "Codename")
    identity_mismatch = any(
        before_metadata.get(key, "Nezjištěno") != after_metadata.get(key, "Nezjištěno")
        and "Nezjištěno" not in {
            before_metadata.get(key, "Nezjištěno"), after_metadata.get(key, "Nezjištěno")
        }
        for key in identity_fields
    )

    before_counts = dict(before.issue_counts)
    after_counts = dict(after.issue_counts)
    labels = tuple(dict.fromkeys((*before_counts.keys(), *after_counts.keys())))
    issue_deltas = tuple(
        BugreportDelta(label, before_counts.get(label, 0), after_counts.get(label, 0))
        for label in labels
    )
    before_sections, after_sections = set(before.sections), set(after.sections)

    return BugreportComparison(
        before_name=before.archive_name,
        after_name=after.archive_name,
        metadata_changes=metadata_changes,
        issue_deltas=issue_deltas,
        added_sections=tuple(sorted(after_sections - before_sections)),
        removed_sections=tuple(sorted(before_sections - after_sections)),
        identity_mismatch=identity_mismatch,
    )
