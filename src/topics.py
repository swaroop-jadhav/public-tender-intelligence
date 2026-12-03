"""Classify tender titles into business topics with keyword rules (German and English).

CPV codes are too broad for sales planning (about a third of the market is just
"IT services" or "software"), so I use the title. A tender can have several topics.
The rules are deliberately simple and transparent, so a sales team can read and
change them. Checked by hand on a random sample, see notebook 04.
"""
import re

TOPICS = {
    "Software development & implementation": (
        r"entwickl|programmier|implementier|individualsoftware|\bapps?\b|portal|webseite|website|internetauftritt"
        r"|frontend|backend|einführung|it-lösung|softwarelösung|plattform|platform|migration|online.?shop"
        r"|automatisier|low.?code|schnittstelle"
    ),
    "Data, BI & AI": (
        r"datenplattform|datenmanagement|datenanalyse|datenauswertung|datenintegration|datenqualität|datenbank"
        r"|\bdata\b|data.?(platform|warehouse|lake|analytics|management|science)|urban data|open data|\bdwh\b"
        r"|\bbi\b|business intelligence|analytics|\bki\b|künstliche intelligenz|machine learning|\bai\b|dashboard"
        r"|reporting|berichtswesen|statistik|auswertung|\bgis\b|geoinformation|geodaten"
    ),
    "Cloud, hosting & operations": (
        r"cloud|rechenzentr|hosting|betrieb|\bserver|infrastruktur|netzwerk|netz\b|storage|speichersystem|backup"
        r"|virtualisier|housing|managed|cluster|wlan|telefon|\bvoip\b"
    ),
    "IT security": (
        r"sicherheit|security|\bsoc\b|siem|penetration|pentest|isms|firewall|cyber|detection|response"
        r"|identity|\biam\b|\bmfa\b|endpoint|verschlüssel|angriffserkennung"
    ),
    "SAP & ERP": r"\bsap\b|\berp\b|s/4|s4hana|hana|finanzwesen|haushaltswesen|personalwirtschaft|zeitwirtschaft|personaleinsatz",
    "Consulting & staffing": (
        r"beratung|berater|consulting|projektmanage|projektleit|\bpmo\b|projektunterstützung|unterstützungsleistung"
        r"|dienstleistungen zur unterstützung|externe unterstützung|coaching|agile|scrum|rolle|senior|architekt"
        r"|personalgestellung|arbeitnehmerüberlassung|it-dienstleistung|it-fachkräfte|schulung|training"
    ),
    "E-government & digitalisation": (
        r"\bozg\b|onlinezugang|digitalisier|digitale|digitales|digitalen|e-akte|eakte|e-government|\begov\b|fachverfahren"
        r"|verwaltungsdigital|bürger|registermodernisierung|smart city|dokumentenmanagement|\bdms\b|vorgangsbearbeitung"
    ),
    "Licences & maintenance": (
        r"lizenz|licen[sc]e|wartung|pflege|subscription|subskription|abonnement|verlängerung|support"
        r"|microsoft|adobe|vmware|oracle|autodesk|citrix|enterprise agreement|handelspartner|hersteller"
        r"|software.?produkt|überlassung|softwarebeschaffung|beschaffung von software|lieferung von software"
    ),
    "Hardware & devices": (
        r"hardware|notebook|laptop|\bpc\b|arbeitsplatzrechner|drucker|monitor|endgerät|tablet|smartphone"
        r"|mobilfunk|ipad|display|beamer"
    ),
    "Broadband networks": r"breitband|glasfaser|wirtschaftlichkeitslücke|gigabit|\bftth\b|netzausbau",
    "Healthcare IT": r"krankenhaus|klinik|\bkis\b|patient|pflegedokumentation|labor|radiolog|pacs|medizin|medication|orbis|\bkhzg\b",
    "Education IT": r"schul|lernplattform|lernmanagement|bildung|digitalpakt|unterricht",
}


def topics_for(title):
    text = (title or "").lower()
    found = [topic for topic, pattern in TOPICS.items() if re.search(pattern, text)]
    # Broadband concessions mention "Betrieb" (operation of the network), which is not IT operations
    if "Broadband networks" in found:
        return ["Broadband networks"]
    return found
