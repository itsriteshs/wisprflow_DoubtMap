import { StudentEntry } from "@/features/sessions/student-entry";

export default async function Page({ params }: { params: Promise<{ code: string }> }) {
  const code = (await params).code.toUpperCase();
  return <StudentEntry key={code} code={code} />;
}
