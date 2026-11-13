import { Link } from 'react-router-dom';
import { Users } from 'lucide-react';
import Button from '@/components/ui/Button';
import { Card, CardDescription, CardHeader, CardTitle } from '@/components/ui/Card';

export function RecruiterOverview({ name }: { name: string }) {
  return (
    <div className="page-stack">
      <section className="page-heading">
        <div>
          <span className="section-kicker">Recruiter workspace</span>
          <h1>Welcome, {name}</h1>
          <p>Screen a batch of resumes against one job description and review the score explanations.</p>
        </div>
        <Link to="/app/ranking">
          <Button><Users size={18} /> Screen candidates</Button>
        </Link>
      </section>
      <Card>
        <CardHeader>
          <CardTitle>What is available now</CardTitle>
          <CardDescription>
            Candidate screening ranks uploaded resumes for one job description. Screening results are not saved yet;
            saved jobs and screening history come in a later release.
          </CardDescription>
        </CardHeader>
      </Card>
    </div>
  );
}
