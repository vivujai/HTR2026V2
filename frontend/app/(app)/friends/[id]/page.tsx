import ProfileView from "@/components/ProfileView";

// Friend ids are only known per request; the app shell reads the path, so render on demand.
export const instant = false;

export default async function FriendProfilePage({ params }: { params: Promise<{ id: string }> }) {
  const { id } = await params;
  return <ProfileView path={`/friends/${encodeURIComponent(id)}/profile`} own={false} />;
}
