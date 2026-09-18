"use client";

import {
  Suspense,
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useRef,
  useState,
} from "react";
import { useSearchParams } from "next/navigation";
import { getRegions } from "@/lib/api/regions";
import { areaCodeOf, type Region } from "@/types/regions";

/**
 * 지역 선택값을 전 화면이 공유한다 (TTJ002).
 * 지역이 필요한 화면(대시보드, 기획 만들기)이 각자 자체 선택기로 이 값을
 * 바꾼다 — 바꾸면 트렌드 레이더 지표가 같은 지역으로 갱신된다 (TTJ017 완료 조건).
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
  // 세션에 저장된 마지막 선택을 첫 렌더에서 곧바로 읽는다(지연 초기화 —
  // effect 안에서 비동기로 복원하면, 그 사이 로그인이 `setRegion(orgLdongCode)`을
  // 먼저 불러도 나중에 도착하는 복원 콜백이 그 값을 덮어쓸 수 있다. 로그인
  // 계정마다 결과가 달랐던 원인 — 하필 기본값이 춘천이라 춘천 계정만
  // 우연히 안 걸렸다). ref로 "초기 추정값"을 따로 잡아 두는 이유는 아래
  // effect에서 "그 사이 다른 값으로 바뀌었는지"를 판별하기 위해서다.
  const [ldongCode, setLdongCode] = useState(() => {
    if (typeof window === "undefined") return DEFAULT_LDONG;
    return sessionStorage.getItem(STORAGE_KEY) ?? DEFAULT_LDONG;
  });
  const initialGuess = useRef(ldongCode);

  useEffect(() => {
    let alive = true;
    getRegions().then((res) => {
      if (!alive) return;
      setRegions(res.regions);

      // 세션 복원값이 실제로 유효한 지역인지는 목록이 와야 알 수 있다.
      // 그 사이 로그인 등으로 이미 다른 값이 설정됐다면 건드리지 않는다
      // (초기 추정값과 다르면 "이미 바뀐 것"으로 본다).
      setLdongCode((current) => {
        if (current !== initialGuess.current) return current;
        const stillValid = res.regions.some((r) => r.ldongCode === current);
        // 수집 대상에서 빠진 지역이 세션에 남아 있으면 무시한다 —
        // 고를 수 없는 지역을 복원해 빈 화면을 보여주는 게 제일 나쁘다
        return stillValid ? current : DEFAULT_LDONG;
      });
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
    <RegionContext.Provider value={value}>
      {/* `useSearchParams()`는 정적 프리렌더 페이지에서 Suspense 경계를
          요구한다 — 앱 전체를 동적 렌더링으로 끌어내리지 않도록 쿼리 동기화만
          이 작은 자식 하나에 가둔다(화면엔 아무것도 안 그림). */}
      <Suspense fallback={null}>
        <RegionQuerySync regions={regions} setRegion={setRegion} setArea={setArea} />
      </Suspense>
      {children}
    </RegionContext.Provider>
  );
}

/**
 * `?region=`·`?area=` 쿼리를 지역 선택에 반영한다 — 클라이언트 라우팅으로
 * 들어와도(지도 클릭, 기회 알림 "보기") 반응하도록 `useSearchParams()`를 쓴다
 * (`RegionProvider`는 루트 레이아웃에 상주해 페이지 이동으로 다시 마운트되지
 * 않는다 — mount 시점 `window.location.search` 1회만 읽으면 새로고침 없이는
 * 무시된다. 클릭해도 있던 지역 그대로 보이던 원인이었다).
 */
function RegionQuerySync({
  regions,
  setRegion,
  setArea,
}: {
  regions: Region[];
  setRegion: (ldongCode: string) => void;
  setArea: (areaCode: string) => void;
}) {
  const searchParams = useSearchParams();
  const regionParam = searchParams.get("region");
  const areaParam = searchParams.get("area");

  useEffect(() => {
    if (regions.length === 0) return;
    // setState는 effect 본문에서 동기 호출하지 않는다(린트 금지, cascading
    // render) — 마운트 effect와 같은 관례로 콜백 안에서 호출한다.
    Promise.resolve().then(() => {
      if (regionParam && regions.some((r) => r.ldongCode === regionParam)) {
        setRegion(regionParam);
      } else if (areaParam) {
        setArea(areaParam);
      }
    });
  }, [regions, regionParam, areaParam, setRegion, setArea]);

  return null;
}

export function useRegion() {
  const ctx = useContext(RegionContext);
  if (!ctx) throw new Error("useRegion 은 RegionProvider 안에서만 쓸 수 있다");
  return ctx;
}
