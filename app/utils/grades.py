from app.models.student import GradeLevel

# Grades that use the kindergarten (developmental) module instead of exams
KG_GRADES = {GradeLevel.NURSERY, GradeLevel.KG}


def is_kg(value) -> bool:
    try:
        return GradeLevel(value) in KG_GRADES
    except (ValueError, TypeError):
        return False