"use client";
import ActivityLog from "@/components/ActivityLog";
import { MissionCard, useMissions } from "@/components/Missions";

export default function MissionsPage() {
  const { missions, complete } = useMissions();
  const active = missions.filter((m) => m.status === "active");
  const done = missions.filter((m) => m.status === "completed");
  return (
    <div className="flex min-h-screen">
      <main className="mx-auto w-full max-w-3xl flex-1 p-6">
        <h1 className="text-3xl font-bold">Your Missions</h1>
        <p className="text-sm text-gray-500">Complete missions to earn XP, reduce your carbon footprint, and level up your plant!</p>
        <h2 className="mt-6 text-lg font-bold">Active Missions <span className="pill ml-1">{active.length}</span></h2>
        <div className="mt-3 flex flex-col gap-4">{active.map((m) => <MissionCard key={m.id} m={m} onComplete={complete} />)}</div>
        <h2 className="mt-8 text-lg font-bold">Completed <span className="pill ml-1">{done.length}</span></h2>
        <div className="mt-3 flex flex-col gap-4">{done.map((m) => <MissionCard key={m.id} m={m} />)}</div>
      </main>
      <ActivityLog />
    </div>
  );
}
