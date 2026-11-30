import { TeacherLobby } from "@/features/sessions/teacher-lobby";

export default async function Page({ params }: { params: Promise<{ code: string }> }) {
  const code = (await params).code.toUpperCase();
  return <TeacherLobby key={code} code={code} />;
}
