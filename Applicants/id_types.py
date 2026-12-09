"""Identification documents accepted for registration (COMELEC list), plus the PSA birth certificate.

Student IDs, the Community Tax Certificate (cedula) and PNP clearances are not accepted.
"""
VALID_ID_TYPES = [
    ("PHILSYS", "National ID (PhilSys)"),
    ("POSTAL", "Postal ID"),
    ("PWD", "PWD ID"),
    ("SENIOR", "Senior Citizen's ID"),
    ("DRIVERS_LICENSE", "LTO Driver's License / Student Permit"),
    ("NBI", "NBI Clearance"),
    ("PASSPORT", "Philippine Passport"),
    ("SSS_GSIS_UMID", "SSS / GSIS / UMID"),
    ("IBP", "IBP ID"),
    ("PRC", "PRC License"),
    ("NCIP", "NCIP Certificate of Confirmation"),
    ("BARANGAY", "Barangay ID / Certification with photo"),
    ("PSA_BIRTH_CERTIFICATE", "PSA Birth Certificate"),
]
VALID_ID_CODES = {code for code, _ in VALID_ID_TYPES}
# No longer offered ("Other" was removed); kept so older applications still show their label.
RETIRED_ID_TYPES = [("OTHER_GOVERNMENT", "Other")]
# Model choices: everything ever stored.
ID_TYPE_CHOICES = VALID_ID_TYPES + RETIRED_ID_TYPES
VALID_ID_LABELS = dict(ID_TYPE_CHOICES)


def id_type_label(code):
    return VALID_ID_LABELS.get(code, "")
NOT_ACCEPTED_NOTE = ("Only the documents on this list are accepted. "
                     "Not accepted: Student ID, Cedula (Community Tax Certificate) and PNP clearance.")
