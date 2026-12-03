import { Link } from "react-router-dom";
import { Button, DataTable, PageHeader } from "../components/ui";
import { useRows } from "../hooks/use-rows";
import { Status } from "../components/status-badge";
import { QueryState } from "../components/query-state";
import { cell } from "../lib/demo";

export function InterviewFeedback() {
  const interviews = useRows("/api/v1/interviews");
  const rows = interviews.data || [];
  const pending = rows.filter((row) => !row.my_feedback_id && row.status !== "cancelled");
  const submitted = rows.filter((row) => row.my_feedback_id);
  return (
    <section className="space-y-5">
      <PageHeader
        title="Interview feedback"
        subtitle="Interviewers and recruiters submit scorecards here. This is not a hiring decision."
        actions={<Link to="/interviews" className="text-sm font-semibold text-primary">Open schedule</Link>}
      />
      <h2 className="text-sm font-bold">Waiting on your scorecard</h2>
      <QueryState query={interviews}>
        <DataTable
          rows={pending}
          columns={[
            { key: "candidate_name", label: "Candidate", render: (row) => cell(row.candidate_name) },
            { key: "job_title", label: "Job", render: (row) => cell(row.job_title) },
            { key: "round_name", label: "Round", render: (row) => cell(row.round_name) },
            { key: "scheduled_start", label: "When", render: (row) => cell(row.scheduled_start) },
            { key: "status", label: "Status", render: (row) => <Status value={row.status} /> },
            { key: "id", label: "Scorecard", render: (row) => <Link to={"/interviews/" + row.id + "/feedback"}><Button>Submit feedback</Button></Link> },
          ]}
          emptyTitle="No scorecards waiting"
          emptyBody="Assigned interviews appear here for the interviewer or recruiter who needs to score them."
        />
      </QueryState>
      <h2 className="text-sm font-bold">Submitted</h2>
      <DataTable
        rows={submitted}
        columns={[
          { key: "candidate_name", label: "Candidate", render: (row) => cell(row.candidate_name) },
          { key: "round_name", label: "Round", render: (row) => cell(row.round_name) },
          { key: "my_rating", label: "Rating", render: (row) => cell(row.my_rating) },
          { key: "my_recommendation", label: "Recommendation", render: (row) => cell(row.my_recommendation) },
          { key: "id", label: "Scorecard", render: (row) => <Link className="font-semibold text-primary" to={"/interviews/" + row.id + "/feedback"}>Review</Link> },
        ]}
        emptyTitle="No feedback submitted yet"
        emptyBody="Submitted scorecards stay here so you can revisit them."
      />
    </section>
  );
}
