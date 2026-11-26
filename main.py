from dataclasses import dataclass, field
from enum import Enum
from typing import Dict, List, Optional


class EligibilityStage(str, Enum):
    STAGE_1_FEE_CLEARANCE = "Stage 1: Fee & No-Dues Clearance"
    STAGE_2_ATTENDANCE = "Stage 2: Attendance Compliance"
    STAGE_3_LAB_COMPLETION = "Stage 3: Laboratory & Practical Completion"
    STAGE_4_INTERNAL_ASSESSMENT = "Stage 4: Continuous Internal Assessment (CIA)"


class ClearanceStatus(str, Enum):
    CLEARED = "ELIGIBLE FOR HALL TICKET"
    CONDITIONAL = "CONDITIONAL (CONDONATION REQUIRED)"
    DETAINED = "INELIGIBLE / DETAINED"


@dataclass(frozen=True)
class ExamEligibilityPolicy:
    """Institutional examination rules across all four clearance stages."""
    min_attendance_pct: float = 75.0
    condonation_min_attendance_pct: float = 65.0  # Medical/HoD condonation range [65%, 75%)
    require_course_wise_attendance: bool = True

    min_lab_attendance_pct: float = 75.0
    min_lab_score_pct: float = 50.0
    require_lab_record_submission: bool = True

    min_internal_assessment_pct: float = 40.0
    require_no_dues_certificate: bool = True
    max_allowed_pending_fee: float = 0.0


@dataclass
class CourseRecord:
    """Academic, attendance, lab, and internal assessment metrics for a single course."""
    course_code: str
    course_name: str
    theory_classes_held: int
    theory_classes_attended: int
    internal_marks_obtained: float
    internal_marks_max: float
    has_lab: bool = False
    lab_sessions_held: int = 0
    lab_sessions_attended: int = 0
    experiments_completed: int = 0
    experiments_required: int = 0
    lab_marks_obtained: float = 0.0
    lab_marks_max: float = 0.0
    lab_record_approved: bool = True

    @property
    def theory_attendance_pct(self) -> float:
        if self.theory_classes_held <= 0:
            return 100.0
        return (self.theory_classes_attended / self.theory_classes_held) * 100.0

    @property
    def lab_attendance_pct(self) -> float:
        if not self.has_lab or self.lab_sessions_held <= 0:
            return 100.0
        return (self.lab_sessions_attended / self.lab_sessions_held) * 100.0

    @property
    def lab_score_pct(self) -> float:
        if not self.has_lab or self.lab_marks_max <= 0:
            return 100.0
        return (self.lab_marks_obtained / self.lab_marks_max) * 100.0

    @property
    def internal_pct(self) -> float:
        if self.internal_marks_max <= 0:
            return 100.0
        return (self.internal_marks_obtained / self.internal_marks_max) * 100.0


@dataclass
class StudentExamProfile:
    """Complete semester profile of a student applying for final examinations."""
    roll_number: str
    student_name: str
    program: str
    semester: int
    tuition_fee_paid: bool
    exam_fee_paid: bool
    pending_dues_amount: float = 0.0
    no_dues_certified: bool = True
    has_approved_medical_condonation: bool = False
    courses: List[CourseRecord] = field(default_factory=list)


@dataclass
class UnmetRequirement:
    """Captures a single failed check with stage, subject context, and remediation details."""
    stage: EligibilityStage
    scope: str  # "Student Account" or specific course code
    requirement: str
    actual_value: str
    expected_value: str
    is_condonable: bool = False


@dataclass
class StageEvaluationSummary:
    """Pass/fail status for each individual stage."""
    stage: EligibilityStage
    passed: bool
    issues_count: int


@dataclass
class EligibilityReport:
    """Comprehensive multi-stage audit report for a student."""
    roll_number: str
    student_name: str
    program: str
    semester: int
    overall_attendance_pct: float
    overall_status: ClearanceStatus
    eligible_courses: List[str]
    detained_courses: List[str]
    stage_summaries: List[StageEvaluationSummary]
    unmet_requirements: List[UnmetRequirement]


class MultiStageExamEligibilityEngine:
    """
    Evaluates examination eligibility across four non-short-circuiting stages:
    1. Fee & No-Dues Clearance
    2. Attendance Compliance (Aggregate & Course-wise)
    3. Laboratory & Practical Completion
    4. Continuous Internal Assessment (CIA) Minimums
    """

    def __init__(self, policy: Optional[ExamEligibilityPolicy] = None):
        self.policy = policy or ExamEligibilityPolicy()

    def _validate_profile(self, student: StudentExamProfile) -> None:
        if not student.roll_number.strip() or not student.student_name.strip():
            raise ValueError("Roll number and student name must be non-empty.")
        if not student.courses:
            raise ValueError(f"Student '{student.roll_number}' has no registered courses.")
        if student.pending_dues_amount < 0:
            raise ValueError("Pending dues amount cannot be negative.")

        for c in student.courses:
            if c.theory_classes_attended > c.theory_classes_held or c.theory_classes_held < 0:
                raise ValueError(f"Invalid theory attendance counts in {c.course_code}.")
            if c.internal_marks_obtained < 0 or c.internal_marks_obtained > c.internal_marks_max:
                raise ValueError(f"Invalid internal marks in {c.course_code}.")
            if c.has_lab:
                if c.lab_sessions_attended > c.lab_sessions_held or c.lab_sessions_held < 0:
                    raise ValueError(f"Invalid lab attendance counts in {c.course_code}.")
                if c.experiments_completed > c.experiments_required or c.experiments_required < 0:
                    raise ValueError(f"Invalid experiment counts in {c.course_code}.")
                if c.lab_marks_obtained < 0 or c.lab_marks_obtained > c.lab_marks_max:
                    raise ValueError(f"Invalid lab marks in {c.course_code}.")

    def _check_stage_1_fees(self, student: StudentExamProfile) -> List[UnmetRequirement]:
        issues: List[UnmetRequirement] = []
        stage = EligibilityStage.STAGE_1_FEE_CLEARANCE

        if not student.tuition_fee_paid:
            issues.append(
                UnmetRequirement(
                    stage=stage,
                    scope="Student Account",
                    requirement="Semester Tuition Fee Payment",
                    actual_value="Unpaid",
                    expected_value="Paid in Full",
                )
            )

        if not student.exam_fee_paid:
            issues.append(
                UnmetRequirement(
                    stage=stage,
                    scope="Student Account",
                    requirement="End-Semester Examination Fee",
                    actual_value="Unpaid",
                    expected_value="Paid before deadline",
                )
            )

        if student.pending_dues_amount > self.policy.max_allowed_pending_fee:
            issues.append(
                UnmetRequirement(
                    stage=stage,
                    scope="Student Account",
                    requirement="Outstanding Library/Hostel/Lab Dues",
                    actual_value=f"INR {student.pending_dues_amount:,.2f}",
                    expected_value=f"<= INR {self.policy.max_allowed_pending_fee:,.2f}",
                )
            )

        if self.policy.require_no_dues_certificate and not student.no_dues_certified:
            issues.append(
                UnmetRequirement(
                    stage=stage,
                    scope="Student Account",
                    requirement="Departmental No-Dues Clearance",
                    actual_value="Not Certified",
                    expected_value="Certified",
                )
            )

        return issues

    def _check_stage_2_attendance(
        self, student: StudentExamProfile, overall_att_pct: float
    ) -> Tuple[List[UnmetRequirement], set[str], set[str]]:
        issues: List[UnmetRequirement] = []
        detained_courses: set[str] = set()
        condonable_courses: set[str] = set()
        stage = EligibilityStage.STAGE_2_ATTENDANCE

        # Aggregate attendance check
        if overall_att_pct < self.policy.min_attendance_pct:
            in_condonation = (
                overall_att_pct >= self.policy.condonation_min_attendance_pct
                and student.has_approved_medical_condonation
            )
            if not in_condonation:
                can_condone = overall_att_pct >= self.policy.condonation_min_attendance_pct
                issues.append(
                    UnmetRequirement(
                        stage=stage,
                        scope="Overall Aggregate",
                        requirement="Minimum Aggregate Attendance",
                        actual_value=f"{overall_att_pct:.2f}%",
                        expected_value=f">= {self.policy.min_attendance_pct:.2f}%",
                        is_condonable=can_condone,
                    )
                )

        # Course-wise theory attendance check
        if self.policy.require_course_wise_attendance:
            for c in student.courses:
                att = c.theory_attendance_pct
                if att < self.policy.min_attendance_pct:
                    if (
                        att >= self.policy.condonation_min_attendance_pct
                        and student.has_approved_medical_condonation
                    ):
                        condonable_courses.add(c.course_code)
                    else:
                        can_condone = att >= self.policy.condonation_min_attendance_pct
                        detained_courses.add(c.course_code)
                        issues.append(
                            UnmetRequirement(
                                stage=stage,
                                scope=f"{c.course_code} ({c.course_name})",
                                requirement="Minimum Theory Attendance",
                                actual_value=f"{att:.2f}% ({c.theory_classes_attended}/{c.theory_classes_held})",
                                expected_value=f">= {self.policy.min_attendance_pct:.2f}%",
                                is_condonable=can_condone,
                            )
                        )

        return issues, detained_courses, condonable_courses

    def _check_stage_3_labs(
        self, student: StudentExamProfile
    ) -> Tuple[List[UnmetRequirement], set[str]]:
        issues: List[UnmetRequirement] = []
        detained_courses: set[str] = set()
        stage = EligibilityStage.STAGE_3_LAB_COMPLETION

        for c in student.courses:
            if not c.has_lab:
                continue

            course_failed = False
            scope = f"{c.course_code} ({c.course_name})"

            if c.lab_attendance_pct < self.policy.min_lab_attendance_pct:
                course_failed = True
                issues.append(
                    UnmetRequirement(
                        stage=stage,
                        scope=scope,
                        requirement="Minimum Lab Session Attendance",
                        actual_value=f"{c.lab_attendance_pct:.2f}% ({c.lab_sessions_attended}/{c.lab_sessions_held})",
                        expected_value=f">= {self.policy.min_lab_attendance_pct:.2f}%",
                    )
                )

            if c.experiments_completed < c.experiments_required:
                course_failed = True
                issues.append(
                    UnmetRequirement(
                        stage=stage,
                        scope=scope,
                        requirement="Mandatory Lab Experiments Completed",
                        actual_value=f"{c.experiments_completed}/{c.experiments_required}",
                        expected_value=f"{c.experiments_required}/{c.experiments_required}",
                    )
                )

            if c.lab_score_pct < self.policy.min_lab_score_pct:
                course_failed = True
                issues.append(
                    UnmetRequirement(
                        stage=stage,
                        scope=scope,
                        requirement="Minimum Continuous Lab Evaluation Score",
                        actual_value=f"{c.lab_score_pct:.2f}% ({c.lab_marks_obtained:.1f}/{c.lab_marks_max:.1f})",
                        expected_value=f">= {self.policy.min_lab_score_pct:.2f}%",
                    )
                )

            if self.policy.require_lab_record_submission and not c.lab_record_approved:
                course_failed = True
                issues.append(
                    UnmetRequirement(
                        stage=stage,
                        scope=scope,
                        requirement="Certified Lab Record / Journal Submission",
                        actual_value="Pending / Uncertified",
                        expected_value="Certified by Lab Faculty",
                    )
                )

            if course_failed:
                detained_courses.add(c.course_code)

        return issues, detained_courses

    def _check_stage_4_internals(
        self, student: StudentExamProfile
    ) -> Tuple[List[UnmetRequirement], set[str]]:
        issues: List[UnmetRequirement] = []
        detained_courses: set[str] = set()
        stage = EligibilityStage.STAGE_4_INTERNAL_ASSESSMENT

        for c in student.courses:
            ia_pct = c.internal_pct
            if ia_pct < self.policy.min_internal_assessment_pct:
                detained_courses.add(c.course_code)
                issues.append(
                    UnmetRequirement(
                        stage=stage,
                        scope=f"{c.course_code} ({c.course_name})",
                        requirement="Minimum Internal Assessment (CIA) Marks",
                        actual_value=f"{ia_pct:.2f}% ({c.internal_marks_obtained:.1f}/{c.internal_marks_max:.1f})",
                        expected_value=f">= {self.policy.min_internal_assessment_pct:.2f}%",
                    )
                )

        return issues, detained_courses

    def evaluate_student(self, student: StudentExamProfile) -> EligibilityReport:
        """Runs all 4 eligibility stages without early exit and compiles every unmet condition."""
        self._validate_profile(student)

        total_held = sum(c.theory_classes_held for c in student.courses)
        total_attended = sum(c.theory_classes_attended for c in student.courses)
        overall_att_pct = (total_attended / total_held) * 100.0 if total_held > 0 else 100.0

        s1_issues = self._check_stage_1_fees(student)
        s2_issues, s2_detained, s2_condoned = self._check_stage_2_attendance(student, overall_att_pct)
        s3_issues, s3_detained = self._check_stage_3_labs(student)
        s4_issues, s4_detained = self._check_stage_4_internals(student)

        all_issues = s1_issues + s2_issues + s3_issues + s4_issues

        stage_summaries = [
            StageEvaluationSummary(EligibilityStage.STAGE_1_FEE_CLEARANCE, len(s1_issues) == 0, len(s1_issues)),
            StageEvaluationSummary(EligibilityStage.STAGE_2_ATTENDANCE, len(s2_issues) == 0, len(s2_issues)),
            StageEvaluationSummary(EligibilityStage.STAGE_3_LAB_COMPLETION, len(s3_issues) == 0, len(s3_issues)),
            StageEvaluationSummary(EligibilityStage.STAGE_4_INTERNAL_ASSESSMENT, len(s4_issues) == 0, len(s4_issues)),
        ]

        # If Stage 1 (Fee Clearance) fails, hall ticket is blocked across all courses
        if s1_issues:
            detained_set = {c.course_code for c in student.courses}
            eligible_list: List[str] = []
        else:
            detained_set = s2_detained | s3_detained | s4_detained
            eligible_list = [c.course_code for c in student.courses if c.course_code not in detained_set]

        detained_list = [c.course_code for c in student.courses if c.course_code in detained_set]

        if not all_issues and not s2_condoned:
            status = ClearanceStatus.CLEARED
        elif not all_issues and s2_condoned:
            status = ClearanceStatus.CONDITIONAL
        else:
            status = ClearanceStatus.DETAINED

        return EligibilityReport(
            roll_number=student.roll_number,
            student_name=student.student_name,
            program=student.program,
            semester=student.semester,
            overall_attendance_pct=round(overall_att_pct, 2),
            overall_status=status,
            eligible_courses=eligible_list,
            detained_courses=detained_list,
            stage_summaries=stage_summaries,
            unmet_requirements=all_issues,
        )

    @staticmethod
    def format_report(report: EligibilityReport) -> str:
        """Formats an audit-ready multi-stage eligibility report."""
        width = 96
        border = "=" * width
        divider = "-" * width

        lines = [
            border,
            f"{'MULTI-STAGE EXAMINATION ELIGIBILITY AUDIT':^{width}}",
            border,
            f"Roll No  : {report.roll_number:<22} Name    : {report.student_name}",
            f"Program  : {report.program:<22} Semester: {report.semester}",
            f"Aggregate Attendance: {report.overall_attendance_pct:.2f}%       Decision: {report.overall_status.value}",
            divider,
            "STAGE-BY-STAGE VERIFICATION:",
        ]

        for st in report.stage_summaries:
            tag = "[PASS]" if st.passed else f"[FAIL - {st.issues_count} issue(s)]"
            lines.append(f"  {st.stage.value:<48} {tag}")

        lines.extend(
            [
                divider,
                f"Eligible Courses ({len(report.eligible_courses)}) : {', '.join(report.eligible_courses) or 'None'}",
                f"Detained Courses ({len(report.detained_courses)}) : {', '.join(report.detained_courses) or 'None'}",
            ]
        )

        if report.unmet_requirements:
            lines.extend([divider, "UNMET REQUIREMENTS (ACTION REQUIRED):"])
            for idx, req in enumerate(report.unmet_requirements, start=1):
                condone_note = " [Condonation Applicable w/ Medical Proof]" if req.is_condonable else ""
                lines.append(
                    f"  {idx}. [{req.stage.value}] {req.scope}\n"
                    f"     - Condition : {req.requirement}\n"
                    f"     - Actual    : {req.actual_value} | Required: {req.expected_value}{condone_note}"
                )
        else:
            lines.extend([divider, "All institutional requirements satisfied. Hall ticket cleared."])

        lines.append(border)
        return "\n".join(lines)


# --- Example Execution ---
if __name__ == "__main__":
    engine = MultiStageExamEligibilityEngine()

    students = [
        # Student 1: Passes all 4 stages cleanly
        StudentExamProfile(
            roll_number="24CS1012",
            student_name="Harini Venkatesh",
            program="B.Tech CSE",
            semester=5,
            tuition_fee_paid=True,
            exam_fee_paid=True,
            pending_dues_amount=0.0,
            no_dues_certified=True,
            courses=[
                CourseRecord("CS501", "Operating Systems", 40, 35, 34, 40, has_lab=True, lab_sessions_held=12, lab_sessions_attended=11, experiments_completed=10, experiments_required=10, lab_marks_obtained=44, lab_marks_max=50, lab_record_approved=True),
                CourseRecord("CS502", "Computer Networks", 38, 32, 29, 40, has_lab=True, lab_sessions_held=10, lab_sessions_attended=9, experiments_completed=8, experiments_required=8, lab_marks_obtained=41, lab_marks_max=50, lab_record_approved=True),
            ],
        ),
        # Student 2: Fails multiple criteria across Stages 1, 2, 3, and 4
        StudentExamProfile(
            roll_number="24CS1047",
            student_name="Tarun Reddy",
            program="B.Tech CSE",
            semester=5,
            tuition_fee_paid=True,
            exam_fee_paid=False,
            pending_dues_amount=1_500.0,
            no_dues_certified=False,
            courses=[
                CourseRecord("CS501", "Operating Systems", 40, 27, 14, 40, has_lab=True, lab_sessions_held=12, lab_sessions_attended=8, experiments_completed=7, experiments_required=10, lab_marks_obtained=22, lab_marks_max=50, lab_record_approved=False),
                CourseRecord("CS502", "Computer Networks", 38, 31, 24, 40, has_lab=True, lab_sessions_held=10, lab_sessions_attended=9, experiments_completed=8, experiments_required=8, lab_marks_obtained=38, lab_marks_max=50, lab_record_approved=True),
            ],
        ),
    ]

    for s in students:
        audit_report = engine.evaluate_student(s)
        print(engine.format_report(audit_report))
        print()
