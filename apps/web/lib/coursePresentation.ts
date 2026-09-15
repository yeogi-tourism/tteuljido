import type { CourseItem } from "@/types/proposalDetail";

export function activityLabel(item: Pick<CourseItem, "category" | "placeName" | "evidence">) {
  if (item.category === "음식점") return /카페|커피|찻집/.test(item.evidence.reason ?? "") ? "카페·휴식" : "식사";
  if (item.category === "숙박") return "숙박";
  if (/놀이공원|놀이동산|놀이기구/.test(`${item.placeName} ${item.evidence.reason ?? ""}`)) return "놀이공원";
  if (/테마파크/.test(`${item.placeName} ${item.evidence.reason ?? ""}`)) return "테마파크";
  return item.category;
}

export function courseRole(item: CourseItem) {
  const label = activityLabel(item);
  if (label === "카페·휴식") return "관광 사이 음료와 휴식을 즐기는 구간입니다. 식사 제공 여부는 별도로 확인합니다.";
  if (label === "식사") return "관광 사이 식사와 휴식을 배치하는 구간입니다. 메뉴와 단체 수용 여부를 확인해 운영합니다.";
  if (label === "숙박") return "당일 일정을 마무리하고 다음 날 여행을 준비하는 체류 거점입니다.";
  if (label === "놀이공원") return "놀이와 체험에 시간을 배정하는 구간입니다. 이용 제한과 대기시간을 확인해 체류시간을 조정합니다.";
  return `${item.day}일차 ${item.slot}에 배치한 ${label} 방문 구간입니다.${item.evidence.role ? ` ${item.evidence.role} 역할로 구성했습니다.` : ""}`;
}

