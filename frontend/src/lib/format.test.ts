import assert from "node:assert/strict";
import { describe, it } from "node:test";

import { addDays, compare, fmtDate, fmtDateTime, fmtMad, fmtPct, parseLocal } from "./format";
import { anchorDay, presetRange, validRange } from "./period";

const nbsp = (text: string) => text.replace(/[\u202f\u00a0]/g, " ");

describe("format", () => {
  it("formats money from centimes in dirhams", () => {
    assert.equal(nbsp(fmtMad(123456)), "1 234,56 DH");
    assert.equal(fmtMad(null), "—");
  });

  it("formats percentages the French way", () => {
    assert.equal(nbsp(fmtPct(0.1734)), "17,3 %");
    assert.equal(fmtPct(undefined), "—");
  });

  it("parses dates as local time without shifting the day", () => {
    assert.equal(parseLocal("2026-12-19").getDate(), 19);
    assert.equal(fmtDate("2026-12-19 15:00:00"), "19/12/2026");
    assert.equal(fmtDateTime("2026-12-19 09:05:00"), "19/12/2026 à 09:05");
    assert.equal(addDays("2026-12-30", 3), "2027-01-02");
  });

  it("tells whether a change is good news", () => {
    assert.deepEqual(compare(0.18, 0.2, false, "points"), { text: "−2,0 pt", trend: "better" });
    assert.deepEqual(compare(110, 100, true), { text: "+10,0 %", trend: "better" });
    assert.equal(compare(5, 0, true), null);
    assert.equal(compare(null, 1, true), null);
  });
});

describe("period", () => {
  it("anchors on the last data day when data stops before today", () => {
    assert.equal(anchorDay("2026-12-20", "2026-12-19"), "2026-12-19");
    assert.equal(anchorDay("2026-12-20", null), "2026-12-20");
  });

  it("builds presets", () => {
    assert.deepEqual(presetRange("30d", "2026-12-19"), { preset: "30d", from: "2026-11-20", to: "2026-12-19" });
    assert.deepEqual(presetRange("mtd", "2026-12-19"), { preset: "mtd", from: "2026-12-01", to: "2026-12-19" });
  });

  it("validates custom ranges", () => {
    assert.equal(validRange("2026-12-01", "2026-12-19"), null);
    assert.match(validRange("2026-12-19", "2026-12-01") ?? "", /précéder/);
    assert.match(validRange("2024-01-01", "2026-12-01") ?? "", /366/);
  });
});
