from fastapi import FastAPI, Depends, HTTPException, status
from sqlalchemy.orm import Session
from sqlalchemy import func

from database import Base, engine, get_db
import models
import schemas

Base.metadata.create_all(bind=engine)

app = FastAPI(title="Course Enrollment API")


@app.post(
    "/enrollments",
    response_model=schemas.EnrollmentOut,
    status_code=status.HTTP_201_CREATED,
)
def create_enrollment(payload: schemas.EnrollmentCreate, db: Session = Depends(get_db)):
    student = db.get(models.Student, payload.student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    course = db.get(models.Course, payload.course_id)
    if not course:
        raise HTTPException(status_code=404, detail="Course not found")

    if student.status != "ACTIVE":
        raise HTTPException(status_code=400, detail="Student is not active")

    if course.status != "OPEN":
        raise HTTPException(status_code=400, detail="Course is not open")

    existing = (
        db.query(models.Enrollment)
        .filter(
            models.Enrollment.student_id == payload.student_id,
            models.Enrollment.course_id == payload.course_id,
        )
        .first()
    )
    if existing:
        raise HTTPException(
            status_code=400, detail="Student already enrolled in this course"
        )

    current_count = (
        db.query(func.count(models.Enrollment.id))
        .filter(models.Enrollment.course_id == payload.course_id)
        .scalar()
    )
    if current_count >= course.max_students:
        raise HTTPException(status_code=400, detail="Course is full")

    enrollment = models.Enrollment(
        student_id=payload.student_id, course_id=payload.course_id
    )
    db.add(enrollment)
    db.commit()
    db.refresh(enrollment)

    return enrollment


@app.get("/students/{student_id}/courses", response_model=schemas.StudentCoursesOut)
def get_student_courses(student_id: int, db: Session = Depends(get_db)):
    student = db.get(models.Student, student_id)
    if not student:
        raise HTTPException(status_code=404, detail="Student not found")

    courses = (
        db.query(models.Course)
        .join(models.Enrollment, models.Enrollment.course_id == models.Course.id)
        .filter(models.Enrollment.student_id == student_id)
        .all()
    )

    return schemas.StudentCoursesOut(
        student_id=student.id,
        full_name=student.full_name,
        courses=[schemas.CourseBrief.model_validate(c) for c in courses],
    )
