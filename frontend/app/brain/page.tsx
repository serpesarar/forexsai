"use client";

import SharedNavHeader from "@/components/SharedNavHeader";
import SecondBrainCockpit from "@/components/brain/SecondBrainCockpit";

export default function SecondBrainPage() {
  return (
    <div className="min-h-screen bg-[#0B0F17]">
      <SharedNavHeader activePage="brain" />
      <SecondBrainCockpit />
    </div>
  );
}
