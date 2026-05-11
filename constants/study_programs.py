STUDY_PROGRAMS = [
    "Teknik Informatika",
    "Sistem Informasi",
    "Ilmu Komunikasi",
    "Pariwisata",
]


def normalize_study_program(value):
    if value is None:
        return None

    cleaned = str(value).strip()
    if not cleaned:
        return None

    for program in STUDY_PROGRAMS:
        if program.lower() == cleaned.lower():
            return program

    return None
