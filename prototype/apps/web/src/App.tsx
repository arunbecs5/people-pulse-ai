import { Route, Routes } from "react-router-dom";
import { AuthGuard } from "./components/auth-guard";
import * as Screens from "./pages";

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Screens.Login />} />
      <Route element={<AuthGuard />}>
        <Route path="/" element={<Screens.Dashboard />} />
        <Route path="/ai" element={<Screens.AiWorkspace />} />
        <Route path="/workspace" element={<Screens.Workspace />} />
        <Route path="/me" element={<Screens.Profile />} />
        <Route path="/employees" element={<Screens.Employees />} />
        <Route path="/employees/:employeeId" element={<Screens.EmployeeDetail />} />
        <Route path="/team" element={<Screens.Team />} />
        <Route path="/attendance" element={<Screens.Attendance />} />
        <Route path="/leave" element={<Screens.Leave />} />
        <Route path="/skills" element={<Screens.Skills />} />
        <Route path="/gaps" element={<Screens.SkillGaps />} />
        <Route path="/organization" element={<Screens.Organization />} />
        <Route path="/jobs" element={<Screens.Jobs />} />
        <Route path="/jobs/new" element={<Screens.JobCreate />} />
        <Route path="/jobs/:jobId" element={<Screens.JobDetail />} />
        <Route path="/workflows" element={<Screens.Workflows />} />
        <Route path="/candidates" element={<Screens.Candidates />} />
        <Route path="/candidates/new" element={<Screens.CandidateCreate />} />
        <Route path="/candidates/:candidateId" element={<Screens.CandidateDetail />} />
        <Route path="/interviews" element={<Screens.Interviews />} />
        <Route path="/interviews/feedback" element={<Screens.InterviewFeedback />} />
        <Route path="/interviews/:interviewId/feedback" element={<Screens.InterviewFeedbackDetail />} />
        <Route path="/offers" element={<Screens.Offers />} />
        <Route path="/clients" element={<Screens.Clients />} />
        <Route path="/resources" element={<Screens.Resources />} />
        <Route path="/utilization" element={<Screens.Utilization />} />
        <Route path="/knowledge" element={<Screens.Knowledge />} />
        <Route path="/documents" element={<Screens.Documents />} />
        <Route path="/training" element={<Screens.Training />} />
        <Route path="/models" element={<Screens.Models />} />
        <Route path="/agents" element={<Screens.Agents />} />
        <Route path="/agent-runs" element={<Screens.AgentRuns />} />
        <Route path="/policies" element={<Screens.Policies />} />
        <Route path="/users" element={<Screens.Users />} />
        <Route path="/integrations" element={<Screens.Integrations />} />
        <Route path="/audit" element={<Screens.Audit />} />
        <Route path="/settings" element={<Screens.Settings />} />
      </Route>
    </Routes>
  );
}
