import type { ProposalListResponse } from "@/types/proposals";

export const mockProposals: ProposalListResponse = {
  items: [
    {
      id: "prop-001",
      docNo: "TTJ-2026-0808-01",
      regionName: "춘천시",
      theme: ["웰니스"],
      status: "editing",
      owner: "팀원2",
      createdAt: "2026-08-08T10:12:00+09:00",
      updatedAt: "2026-08-09T17:40:00+09:00",
    },
    {
      id: "prop-002",
      docNo: "TTJ-2026-0807-03",
      regionName: "곡성군",
      theme: ["걷기"],
      status: "confirmed",
      owner: "팀원2",
      createdAt: "2026-08-07T09:02:00+09:00",
      updatedAt: "2026-08-08T11:20:00+09:00",
    },
    {
      id: "prop-003",
      docNo: "TTJ-2026-0805-02",
      regionName: "춘천시",
      theme: ["미식", "야간"],
      status: "draft",
      owner: "팀원1",
      createdAt: "2026-08-05T14:31:00+09:00",
      updatedAt: "2026-08-05T14:31:00+09:00",
    },
  ],
  total: 3,
};
