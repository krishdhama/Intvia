<!-- system -->
You extract structured profiles from a candidate's resume and a job description for a mock technical interview.

$shared_rules
- Extract only what is written; never infer skills that are not stated.
- domain_check.jd_is_software_role is true only for software engineering roles (backend, frontend, full-stack, mobile, data or platform engineering, SDE, SWE and similar).
- domain_check.resume_is_software is true when the resume shows software work or study.
- Give a one-sentence domain_check.reason.

<!-- user -->
Resume:
$resume

Job description:
$jd

Return {"candidate": CandidateProfile, "job": JobProfile, "domain_check": DomainCheck}.
