"""Erzeugt aus einer Auswertung einen gut lesbaren Markdown-Bericht."""

from __future__ import annotations

from auswertung import Bericht
from auswertung import geld as _eur


def _veraenderung(jetzt: float, vorher: float) -> str:
    if vorher == 0:
        return "neu" if jetzt else "–"
    prozent = round((jetzt / vorher - 1) * 100)
    return f"{'+' if prozent > 0 else ''}{prozent} %"


def _prozent(wert: float | None) -> str:
    return "–" if wert is None else f"{wert * 100:.1f} %".replace(".", ",")


def _zelle(text: str, laenge: int = 50) -> str:
    text = text.replace("|", "/")
    return text if len(text) <= laenge else text[: laenge - 1].rstrip() + "…"


def als_markdown(b: Bericht, top: int = 10) -> str:
    w = b.waehrung
    z: list[str] = []
    z.append(f"# Etsy-Wochenbericht vom {b.heute.strftime('%d.%m.%Y')}")
    z.append("")
    z.append("Zeitraum: die letzten 7 Tage, verglichen mit den 7 Tagen davor. Produkte, Tags und Preise beziehen sich auf die letzten 90 Tage.")
    z.append("")

    z.append("## Das Wichtigste in Kürze")
    z.append("")
    z.append("| | Diese Woche | Vorwoche | Veränderung |")
    z.append("|---|---:|---:|---:|")
    z.append(f"| Umsatz | {_eur(b.woche['umsatz'], w)} | {_eur(b.vorwoche['umsatz'], w)} | {_veraenderung(b.woche['umsatz'], b.vorwoche['umsatz'])} |")
    z.append(f"| Bestellungen | {b.woche['bestellungen']} | {b.vorwoche['bestellungen']} | {_veraenderung(b.woche['bestellungen'], b.vorwoche['bestellungen'])} |")
    z.append(f"| Verkaufte Stück | {b.woche['stueck']} | {b.vorwoche['stueck']} | {_veraenderung(b.woche['stueck'], b.vorwoche['stueck'])} |")
    z.append("")

    z.append("## Was du diese Woche tun solltest")
    z.append("")
    for n, tipp in enumerate(b.empfehlungen, 1):
        z.append(f"{n}. {tipp}")
    z.append("")

    z.append("## Produkte")
    z.append("")
    if b.aufrufe_vergleich_von:
        z.append(f"Aufrufe der Woche = Zuwachs seit dem Stand vom {b.aufrufe_vergleich_von.strftime('%d.%m.%Y')}. Conversion = Verkäufe ÷ Aufrufe.")
    else:
        z.append("Aufrufe der Woche gibt es ab dem zweiten Bericht (das Skript merkt sich jede Woche den Stand). Bis dahin ist die Conversion grob geschätzt: Verkäufe der letzten 90 Tage ÷ alle Aufrufe des Inserats.")
    z.append("")
    z.append("| Produkt | Preis | Stück Woche | Stück Vorwoche | Umsatz 90 Tage | Aufrufe Woche | Aufrufe gesamt | Favoriten | Conversion |")
    z.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for p in b.produkte[:top]:
        conv = p.conversion_woche if p.aufrufe_woche else p.conversion_gesamt
        titel = _zelle(p.titel) + ("" if p.aktiv else " *(nicht mehr aktiv)*")
        z.append(
            f"| {titel} | {_eur(p.preis, w) if p.preis is not None else '–'} | {p.stueck_woche} | {p.stueck_vorwoche} | "
            f"{_eur(p.umsatz_90, w)} | {p.aufrufe_woche if p.aufrufe_woche is not None else '–'} | {p.aufrufe} | {p.favoriten} | {_prozent(conv)} |"
        )
    if len(b.produkte) > top:
        z.append("")
        z.append(f"… und {len(b.produkte) - top} weitere Produkte (vollständig in der CSV-Datei).")
    z.append("")

    z.append("## Suchbegriffe und Tags")
    z.append("")
    z.append("Etsy gibt die echten Suchbegriffe deiner Kunden nicht über die API heraus. Darum zeigt der Bericht, welche deiner **Tags** und **Titelwörter** zu Verkäufen führen. Echte Suchbegriffe kannst du optional ergänzen (siehe README, `suchbegriffe.csv`).")
    z.append("")
    z.append("### Tags, die verkaufen")
    z.append("")
    gute = [t for t in b.tags if t["stueck_90"] > 0][:top]
    if gute:
        z.append("| Tag | Inserate | Verkauft (90 T.) | Umsatz je Inserat | Aufrufe je Inserat |")
        z.append("|---|---:|---:|---:|---:|")
        for t in gute:
            z.append(f"| {t['name']} | {t['inserate']} | {t['stueck_90']} | {_eur(t['umsatz_pro_inserat'], w)} | {t['aufrufe_pro_inserat']} |")
    else:
        z.append("Noch keine Verkäufe mit Tags in den letzten 90 Tagen.")
    z.append("")
    schwach = [t for t in b.tags if t["stueck_90"] == 0 and t["inserate"] >= 2]
    if schwach:
        z.append("### Tags ohne Verkauf (auf mehreren Inseraten)")
        z.append("")
        z.append(", ".join(t["name"] for t in schwach[:15]))
        z.append("")
    woerter = [t for t in b.titelwoerter if t["stueck_90"] > 0][:top]
    if woerter:
        z.append("### Starke Wörter im Titel")
        z.append("")
        z.append(", ".join(f"{t['name']} ({_eur(t['umsatz_pro_inserat'], w)} je Inserat)" for t in woerter))
        z.append("")
    if b.suchbegriffe:
        z.append("### Echte Suchbegriffe aus deinen Etsy-Statistiken")
        z.append("")
        z.append("| Suchbegriff | Besuche |")
        z.append("|---|---:|")
        for begriff, besuche in b.suchbegriffe[:top]:
            z.append(f"| {begriff} | {besuche} |")
        z.append("")

    z.append("## Preise")
    z.append("")
    if b.preisstufen:
        z.append("| Preisstufe | Inserate | Verkauft (90 T.) | Umsatz je Inserat | Anteil Inserate mit Verkauf |")
        z.append("|---|---:|---:|---:|---:|")
        for s in b.preisstufen:
            z.append(f"| {s['name']} | {s['inserate']} | {s['stueck_90']} | {_eur(s['umsatz_pro_inserat'], w)} | {round(s['verkauft_anteil'] * 100)} % |")
    else:
        z.append("Keine aktiven Inserate gefunden.")
    z.append("")
    z.append("---")
    z.append("Erstellt mit `etsy_auswertung` (nur lesender Zugriff, es wurde nichts in deinem Shop verändert).")
    z.append("")
    return "\n".join(z)


def als_csv_zeilen(b: Bericht) -> list[list]:
    kopf = ["inserat_id", "titel", "aktiv", "preis", "stueck_woche", "umsatz_woche", "stueck_vorwoche",
            "stueck_90", "umsatz_90", "aufrufe_woche", "aufrufe_gesamt", "favoriten", "anzahl_tags", "tags"]
    zeilen = [kopf]
    for p in b.produkte:
        zeilen.append([
            p.inserat_id, p.titel, "ja" if p.aktiv else "nein", p.preis if p.preis is not None else "",
            p.stueck_woche, round(p.umsatz_woche, 2), p.stueck_vorwoche, p.stueck_90, round(p.umsatz_90, 2),
            p.aufrufe_woche if p.aufrufe_woche is not None else "", p.aufrufe, p.favoriten, len(p.tags), ", ".join(p.tags),
        ])
    return zeilen
