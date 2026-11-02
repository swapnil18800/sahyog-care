import CareApp from '@/components/app';
import { notFound } from 'next/navigation';
export default async function Page({
  params,
}: {
  params: Promise<{ workspace: string[] }>;
}) {
  const { workspace } = await params;
  if (
    workspace.length !== 1 ||
    ![
      'doctors',
      'doctor',
      'records',
      'symptoms',
      'clinician',
      'sign-in',
      'sign-up',
      'audit',
      'front-desk',
      'appointments',
    ].includes(workspace[0])
  )
    notFound();
  return <CareApp />;
}
