"use client";

import type { ProposalListItem, ProposalStatus } from "@/types/proposals";
import type { Conditions } from "@/types/proposalDetail";

/**
 * 데모용 저장소.
 *
 * 목록 mock, 상세 mock, 확정 상태가 따로 놀면 "만들었는데 목록에 없다",
 * "확정했는데 편집중으로 보인다" 같은 어긋남이 생긴다. 한 곳에서 관리한다.
 *
 * localStorage 를 쓰는 이유: 시연 도중 탭이 닫히면 만들어둔 기획이 사라진다.
 * 다시 만드는 데 1~2분이 걸리고 심사 자리에서는 그게 길다. 대신 연습 데이터가
 * 쌓이므로 내 기획 화면에 초기화를 둔다.
 *
 * 백엔드가 붙으면 이 파일은 통째로 사라진다. 서버가 저장하고 목록 API 가 읽으면
 * 여기서 하는 일이 전부 불필요해진다.
 */

const KEY = "tj:store";

export interface CreatedProposal {
  id: string;
  docNo: string;
  title: string;
  conditions: Conditions;
  status: ProposalStatus;
  owner: string;
  createdAt: string;
  updatedAt: string;
}

interface Store {
  created: CreatedProposal[];
  /** 기본 목데이터(prop-001 등)를 확정한 경우 */
  confirmed: string[];
}

const EMPTY: Store = { created: [], confirmed: [] };

function read(): Store {
  if (typeof window === "undefined") return EMPTY;
  try {
    const raw = localStorage.getItem(KEY);
    return raw ? (JSON.parse(raw) as Store) : EMPTY;
  } catch {
    return EMPTY;
  }
}

function write(s: Store) {
  if (typeof window === "undefined") return;
  localStorage.setItem(KEY, JSON.stringify(s));
}

/** 관리번호 발번. 실제로는 서버가 매긴다 */
function nextDocNo(seq: number) {
  const d = new Date();
  const ymd = `${d.getFullYear()}-${String(d.getMonth() + 1).padStart(2, "0")}${String(d.getDate()).padStart(2, "0")}`;
  return `TTJ-${ymd}-${String(seq).padStart(2, "0")}`;
}

export function addCreated(conditions: Conditions, title: string) {
  const s = read();
  const seq = s.created.length + 1;
  const now = new Date().toISOString();

  const item: CreatedProposal = {
    id: `prop-new-${seq}`,
    docNo: nextDocNo(seq),
    title,
    conditions,
    status: "draft",
    owner: "나",
    createdAt: now,
    updatedAt: now,
  };

  write({ ...s, created: [item, ...s.created] });
  return item;
}

export function getCreated(id: string): CreatedProposal | undefined {
  return read().created.find((c) => c.id === id);
}

export function listCreated(): CreatedProposal[] {
  return read().created;
}

/** 상태 변경. 새로 만든 기획과 기본 목데이터 양쪽을 처리한다 */
export function setStatus(id: string, status: ProposalStatus) {
  const s = read();
  const created = s.created.map((c) =>
    c.id === id ? { ...c, status, updatedAt: new Date().toISOString() } : c,
  );
  const confirmed =
    status === "confirmed" && !s.confirmed.includes(id)
      ? [...s.confirmed, id]
      : s.confirmed;

  write({ created, confirmed });
}

export function isConfirmed(id: string) {
  const s = read();
  return (
    s.confirmed.includes(id) ||
    s.created.some((c) => c.id === id && c.status === "confirmed")
  );
}

/** 새로 만든 기획을 목록 항목 형태로 */
export function createdAsListItems(): ProposalListItem[] {
  return listCreated().map((c) => ({
    id: c.id,
    docNo: c.docNo,
    regionName: c.conditions.regionLabel.split(" ").pop() ?? c.conditions.regionLabel,
    theme: c.conditions.themes,
    status: c.status,
    owner: c.owner,
    createdAt: c.createdAt,
    updatedAt: c.updatedAt,
  }));
}

/** 연습하며 만든 데이터만 지운다. 기본 목데이터 3건은 코드에 있으므로 남는다 */
export function resetStore() {
  if (typeof window === "undefined") return;
  localStorage.removeItem(KEY);
}
