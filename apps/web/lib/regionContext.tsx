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
import { areaCodeOf, type Region } from "@/types/regions";

/**
 * 지역 선택값을 전 화면이 공유한다 (TTJ002).
 * 헤더 셀렉터에서 바꾸면 트렌드 레이더 지표가 같은 지역으로 갱신된다 — TTJ017 완료 조건.
 *
 * 선택값은 **법정동 시군구 5자리 하나**다. 예전에는 `(areaCode, sigunguCode)` 두 값이었는데,
 * 법정동은 앞 2자리가 곧 시도라 쪼갤 이유가 없다 (`docs/spec/external-api-spec.md` 5장).
 *
 * 세션 유지는 sessionStorage. 로그인이 붙으면 사용자 설정으로 옮긴다.
 */
const STORAGE_KEY = "tj:region";
const DEFAULT_LDONG = "51110"; // 강원특별자치도 춘천시

interface RegionState {
  /** 법정동 시군구 5자리 */
  ldongCode: string;
  regions: Region[];
  label: string;
  setRegion: (ldongCode: string) => void;
  /** 지도에서 시도만 넘어온 경우 — 해당 시도의 첫 기초지자체로 맞춘다 */
  setArea: (areaCode: string) => void;
}

const RegionContext = createContext<RegionState | null>(null);

export function RegionProvider({ children }: { children: React.ReactNode }) {
  const [regions, setRegions] = useState<Region[]>([]);
  const [ldongCode, setLdongCode] = useState(DEFAULT_LDONG);

  useEffect(() => {
    let alive = true;
    getRegions().then((res) => {
      if (!alive) return;
      setRegions(res.regions);

      const saved = sessionStorage.getItem(STORAGE_KEY);
      const params = new URLSearchParams(window.location.search);
      const area = params.get("area");
      // `?region=` 은 시군구를 정확히 지목한다 — 기회 알림에서 그 카드의 지역으로
      // 바로 넘어올 때 쓴다. `?area=` 는 지도에서 시도만 넘어온 경우다
      const region = params.get("region");

      if (region && res.regions.some((r) => r.ldongCode === region)) {
        setLdongCode(region);
      } else if (area) {
        const first = res.regions.find((r) => areaCodeOf(r.ldongCode) === area);
        if (first) setLdongCode(first.ldongCode);
      } else if (saved && res.regions.some((r) => r.ldongCode === saved)) {
        // 수집 대상에서 빠진 지역이 세션에 남아 있으면 무시한다 —
        // 고를 수 없는 지역을 복원해 빈 화면을 보여주는 게 제일 나쁘다
        setLdongCode(saved);
      }
    });
    return () => {
      alive = false;
    };
  }, []);

  const setRegion = useCallback((next: string) => {
    setLdongCode(next);
    sessionStorage.setItem(STORAGE_KEY, next);
  }, []);

  const setArea = useCallback(
    (areaCode: string) => {
      const first = regions.find((r) => areaCodeOf(r.ldongCode) === areaCode);
      if (first) setRegion(first.ldongCode);
    },
    [regions, setRegion],
  );

  const label = useMemo(() => {
    const hit = regions.find((r) => r.ldongCode === ldongCode);
    return hit ? `${hit.areaName} ${hit.sigunguName}` : "지역 선택";
  }, [regions, ldongCode]);

  const value = useMemo(
    () => ({ ldongCode, regions, label, setRegion, setArea }),
    [ldongCode, regions, label, setRegion, setArea],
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
