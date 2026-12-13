from dataclasses import dataclass


@dataclass(frozen=True)
class KpiCard:
    title: str
    value: str
    subtitle: str = ""
    link_url: str = ""
    link_label: str = ""
