import { describe, expect, it } from "vitest";
import { hasKey, translate } from "./translate";

describe("vi.json", () => {
  it("renders message_key params and keeps the stop label", () => {
    expect(translate("buttons.stop")).toBe("Dừng");
    expect(translate("notice.scenario_milestone", { stage: "3-5" })).toBe("Đã tới mốc 3-5");
    expect(translate("suggest.buy_champion", { champion: "c_bramble", slot: 2 })).toContain("c_bramble");
    expect(hasKey("recognition.weak")).toBe(true);
    expect(hasKey("suggest.surrender")).toBe(false);
  });
});
