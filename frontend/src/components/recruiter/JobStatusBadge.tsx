import { Badge } from '@/components/ui/Badge';
import type { JobStatus } from '@/types/api';

const styles: Record<JobStatus, { label: string; className: string }> = {
  draft: { label: 'Draft', className: '' },
  open: { label: 'Open', className: 'badge-success' },
  paused: { label: 'Paused', className: 'badge-warning' },
  closed: { label: 'Closed', className: 'badge-muted' },
};

export function JobStatusBadge({ status }: { status: JobStatus }) {
  const style = styles[status];
  return <Badge className={style.className}>{style.label}</Badge>;
}
