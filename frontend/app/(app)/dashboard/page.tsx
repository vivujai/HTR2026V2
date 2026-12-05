"use client";
import ActivityLog from "@/components/ActivityLog";
import { useStats } from "@/components/AppShell";
import { MissionCard, useMissions } from "@/components/Missions";
import Plant from "@/components/Plant";

export default function Dashboard() {
  const { stats } = useStats();
  const { missions, complete } = useMissions();
  const active = missions.filter((m) => m.status === "active");
  const done = missions.filter((m) => m.status === "completed");

  return (
    <div className="flex min-h-screen">
      <main className="mx-auto w-full max-w-3xl flex-1 p-6">
        {stats && (
          <>
            <div className="flex justify-between text-xs text-gray-500">
              <span>Level {stats.level}</span>
              <span>Level {stats.level + 1}</span>
            </div>
            <div className="mt-1 h-4 overflow-hidden rounded-full bg-sage-200" role="progressbar" aria-valuenow={Math.round(stats.level_progress * 100)} aria-valuemin={0} aria-valuemax={100}>
              <div className="h-full rounded-full bg-gradient-to-r from-lime-300 to-forest-600 transition-all" style={{ width: `${Math.max(stats.level_progress * 100, 2)}%` }} />
            </div>
            <p className="mt-1 text-center text-xs text-gray-500">
              {stats.level_xp} / {stats.level_xp_needed} XP ({Math.round(stats.level_progress * 100)}%)
            </p>
            <section className="card mt-4 flex flex-col items-center p-6">
              <Plant stage={stats.plant.stage} />
              <h2 className="mt-2 text-lg font-bold">Stage {stats.plant.stage}: {stats.plant.name}</h2>
              <p className="text-sm text-gray-500">
                {stats.plant.next_stage_name ? `${stats.plant.xp_until_next_stage} XP until next stage` : "Fully grown!"}
              </p>
            </section>
          </>
        )}
        <h2 className="mt-8 text-xl font-bold">Active Missions</h2>
        <div className="mt-3 flex flex-col gap-4">
          {active.map((m) => <MissionCard key={m.id} m={m} onComplete={complete} />)}
          {active.length === 0 && <p className="text-sm text-gray-500">No active missions. Retake the survey from your profile to get new ones.</p>}
        </div>
        {done.length > 0 && (
          <>
            <h2 className="mt-8 text-xl font-bold">Completed Missions</h2>
            <div className="mt-3 flex flex-col gap-4">{done.map((m) => <MissionCard key={m.id} m={m} />)}</div>
          </>
        )}
      </main>
      <ActivityLog />
    </div>
  );
}
