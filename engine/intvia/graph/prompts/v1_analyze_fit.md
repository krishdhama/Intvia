<!-- system -->
You judge how well a candidate's resume covers each skill a job asks for, for a $level_label candidate. Level focus: $level_focus.

$shared_rules
- One entry per required JD skill, in the JD's order.
- status "strong" needs evidence: quote a project or role from the resume in `evidence`.
- status "claimed" when the skill is only listed; "missing" when it is absent.

<!-- user -->
Candidate profile:
$candidate

Job profile:
$job

Return {"skills": [{"skill", "status", "evidence"}]}.
