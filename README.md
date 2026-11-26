# Multi-Stage-Examination-Eligibility-System
# Multi-Stage Examination Eligibility System

A non-short-circuiting academic compliance and hall-ticket clearance engine written in Python. It evaluates every student across **four sequential institutional gates**—**Fee Clearance**, **Attendance**, **Laboratory Completion**, and **Internal Assessment**—and reports **every unmet requirement** in a single comprehensive audit so students and faculty advisors can remediate all deficiencies simultaneously.

---

## Four-Stage Verification Pipeline

Unlike naive validators that stop at the first failed condition, `MultiStageExamEligibilityEngine` executes all four stages independently:

| Stage | Verification Gate | Default Policy Rules |
| :--- | :--- | :--- |
| **Stage 1** | **Fee & No-Dues Clearance** | Semester tuition fee paid, exam fee paid, pending library/hostel dues $\le 0$, and departmental No-Dues certified. Blocks hall ticket across all courses if unmet. |
| **Stage 2** | **Attendance Compliance** | Aggregate and course-wise theory attendance $\ge 75\%$. Attendance in $[65\%, 75\%)$ is flagged as condonable if medical/HoD approval is present. |
| **Stage 3** | **Laboratory & Practical Completion** | For lab-integrated courses: lab session attendance $\ge 75\%$, all mandatory experiments completed, lab evaluation score $\ge 50\%$, and certified lab record submitted. |
| **Stage 4** | **Continuous Internal Assessment (CIA)** | Course-wise internal assessment marks $\ge 40\%$ of maximum internal marks. |

---

## Project Structure

```text
├── exam_eligibility.py   # Policy config, student/course models, 4-stage audit engine & report formatter
└── README.md             # System documentation
