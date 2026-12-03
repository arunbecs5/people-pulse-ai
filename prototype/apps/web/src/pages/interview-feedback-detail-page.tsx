import { FormEvent, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api, ApiError } from "../lib/api";
import { asRows, cell } from "../lib/demo";
import { Button, Card, ErrorNote, Field, PageHeader, inputClass } from "../components/ui";
import { Status } from "../components/status-badge";
import { QueryState } from "../components/query-state";

type InterviewDetail = Record<string, unknown> & {
  scorecard_criteria?: { name?: string; scale?: number }[];
  panel?: Record<string, unknown>[];
  feedback?: Record<string, unknown>[];
};

export function InterviewFeedbackDetail() {
  const { interviewId } = useParams();
  const navigate = useNavigate();
  const client = useQueryClient();
  const [error, setError] = useState("");
  const query = useQuery({
    queryKey: ["/api/v1/interviews", interviewId],
    enabled: Boolean(interviewId),
    queryFn: () => api<InterviewDetail>("/api/v1/interviews/" + interviewId),
  });
  const interview = query.data;
  const criteria = interview?.scorecard_criteria || [];
  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    const data = new FormData(event.currentTarget);
    try {
      await api("/api/v1/interviews/" + interviewId + "/feedback", {
        method: "POST",
        body: JSON.stringify({
          overall_rating: Number(data.get("rating") || 0),
          recommendation: data.get("recommendation"),
          comments: data.get("comments"),
          criteria: criteria.map((item) => ({
            name: item.name,
            scale: item.scale || 5,
            score: Number(data.get("score-" + item.name) || 0),
          })),
        }),
      });
      await client.invalidateQueries({ queryKey: ["/api/v1/interviews"] });
      navigate("/interviews/feedback");
    } catch (err) {
      setError(err instanceof ApiError ? err.message : "Could not submit feedback");
    }
  }
  return (
    <section className="space-y-5">
      <PageHeader
        title={interview ? `Scorecard · ${cell(interview.candidate_name)}` : "Interview scorecard"}
        subtitle="Recruiters and assigned interviewers submit this form. A hiring manager still records the decision."
        actions={<Link to="/interviews/feedback" className="text-sm font-semibold text-primary">Back to feedback</Link>}
      />
      {error ? <ErrorNote message={error} /> : null}
      <QueryState query={query}>
        {interview ? (
          <>
            <Card>
              <div className="grid gap-3 text-sm md:grid-cols-3">
                <div>Job<br /><b>{cell(interview.job_title)}</b></div>
                <div>Round<br /><b>{cell(interview.round_name)}</b></div>
                <div>When<br /><b>{cell(interview.scheduled_start)}</b></div>
                <div>Status<br /><Status value={interview.status} /></div>
                <div>Your last rating<br /><b>{cell(interview.my_rating)}</b></div>
                <div>Your recommendation<br /><b>{cell(interview.my_recommendation)}</b></div>
              </div>
              <p className="mt-3 text-sm text-muted">Panel: {asRows(interview.panel).map((member) => `${cell(member.first_name)} ${cell(member.last_name)}`).join(", ") || "Not assigned yet"}</p>
            </Card>
            {interview.can_submit ? (
              <form className="grid gap-4 lg:grid-cols-2" onSubmit={submit}>
                <Card>
                  <b>Recommendation</b>
                  <div className="mt-3 grid gap-3">
                    <Field label="Overall rating (1–5)"><input name="rating" type="number" min={1} max={5} step="0.5" className={inputClass} defaultValue={String(interview.my_rating || 4)} required /></Field>
                    <Field label="Recommendation">
                      <select name="recommendation" className={inputClass} defaultValue={String(interview.my_recommendation || "yes")}>
                        <option value="strong_yes">Strong proceed</option>
                        <option value="yes">Proceed</option>
                        <option value="neutral">Hold / another round</option>
                        <option value="no">Reject</option>
                        <option value="strong_no">Strong reject</option>
                      </select>
                    </Field>
                    <Field label="Comments"><textarea name="comments" className={inputClass} rows={4} placeholder="Evidence from the conversation" /></Field>
                  </div>
                </Card>
                <Card>
                  <b>Scorecard</b>
                  <p className="mt-1 text-sm text-muted">Criteria come from the interview workflow. Scores stay advisory.</p>
                  <div className="mt-3 grid gap-3">
                    {criteria.map((item) => (
                      <Field key={String(item.name)} label={`${cell(item.name)} (1–${item.scale || 5})`}>
                        <input name={"score-" + item.name} type="number" min={1} max={item.scale || 5} className={inputClass} defaultValue="3" required />
                      </Field>
                    ))}
                    <Button type="submit">Submit scorecard</Button>
                  </div>
                </Card>
              </form>
            ) : <ErrorNote message="You can view this interview, but only assigned interviewers or recruiters can submit the scorecard." />}
            {asRows(interview.feedback).length ? (
              <Card>
                <b>Submitted feedback</b>
                <div className="mt-3 space-y-3">
                  {asRows(interview.feedback).map((entry) => (
                    <div key={String(entry.id)} className="rounded-xl bg-canvas p-3 text-sm dark:bg-[#242337]">
                      <b>{cell(entry.first_name)} {cell(entry.last_name)}</b>
                      <div className="text-muted">{cell(entry.recommendation)} · rating {cell(entry.overall_rating)}</div>
                      <p className="mt-1">{cell(entry.comments)}</p>
                    </div>
                  ))}
                </div>
              </Card>
            ) : null}
          </>
        ) : null}
      </QueryState>
    </section>
  );
}
