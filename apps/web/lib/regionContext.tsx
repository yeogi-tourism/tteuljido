"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import { getRegions } from "@/lib/api/regions";
import type { Region } from "@/types/regions";

/**
 * 지역 선택값을 전 화면이 공유한다 (TTJ002).
 * 헤더 셀렉터에서 바꾸면 트렌드 레이더 지표가 같은 지역으로 갱신된다 — TTJ017 완료 조건.
 *
 * 세션 유지는 sessionStorage. 로그인이 붙으면 사용자 설정으로 옮긴다.
 */
const STORAGE_KEY = "tj:region";
const DEFAULT = { areaCode: "32", sigunguCode: "1" };

interface RegionState {
  areaCode: string;
  sigunguCode: string;
  regions: Region[];
  label: string;
  setRegion: (areaCode: string, sigunguCode: string) => void;
  /** 지도에서 시도만 넘어온 경우 — 해당 시도의 첫 기초지자체로 맞춘다 */
  setArea: (areaCode: string) => void;
}

const RegionContext = createContext<RegionState | null>(null);

export function RegionProvider({ children }: { children: React.ReactNode }) {
  const [regions, setRegions] = useState<Region[]>([]);
  const [sel, setSel] = useState(DEFAULT);

  useEffect(() => {
    let alive = true;
    getRegions().then((res) => {
      if (!alive) return;
      setRegions(res.regions);

      const saved = sessionStorage.getItem(STORAGE_KEY);
      const area = new URLSearchParams(window.location.search).get("area");

      if (area) {
        const first = res.regions.find((r) => r.areaCode === area);
        if (first)
          setSel({ areaCode: area, sigunguCode: first.sigunguCode });
      } else if (saved) {
        const [areaCode, sigunguCode] = saved.split("/");
        if (areaCode && sigunguCode) setSel({ areaCode, sigunguCode });
      }
    });
    return () => {
      alive = false;
    };
  }, []);

  const setRegion = useCallback((areaCode: string, sigunguCode: string) => {
    setSel({ areaCode, sigunguCode });
    sessionStorage.setItem(STORAGE_KEY, `${areaCode}/${sigunguCode}`);
  }, []);

  const setArea = useCallback(
    (areaCode: string) => {
      const first = regions.find((r) => r.areaCode === areaCode);
      setRegion(areaCode, first?.sigunguCode ?? "1");
    },
    [regions, setRegion],
  );

  const label = useMemo(() => {
    const hit = regions.find(
      (r) => r.areaCode === sel.areaCode && r.sigunguCode === sel.sigunguCode,
    );
    return hit ? `${hit.areaName} ${hit.sigunguName}` : "지역 선택";
  }, [regions, sel]);

  const value = useMemo(
    () => ({ ...sel, regions, label, setRegion, setArea }),
    [sel, regions, label, setRegion, setArea],
  );

  return (
    <RegionContext.Provider value={value}>{children}</RegionContext.Provider>
  );
}

export function useRegion() {
  const ctx = useContext(RegionContext);
  if (!ctx) throw new Error("useRegion 은 RegionProvider 안에서만 쓸 수 있다");
  return ctx;
}
