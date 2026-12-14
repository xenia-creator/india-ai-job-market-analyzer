// ECharts wrapper: registers only the chart types we use and applies the design tokens.
import { BarChart, BoxplotChart, CustomChart, HeatmapChart, LineChart, ScatterChart } from "echarts/charts";
import {
  GridComponent,
  LegendComponent,
  MarkAreaComponent,
  MarkLineComponent,
  TooltipComponent,
  VisualMapComponent,
} from "echarts/components";
import * as echarts from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { useEffect, useRef } from "react";

echarts.use([
  BarChart,
  BoxplotChart,
  CustomChart,
  HeatmapChart,
  LineChart,
  ScatterChart,
  GridComponent,
  LegendComponent,
  MarkAreaComponent,
  MarkLineComponent,
  TooltipComponent,
  VisualMapComponent,
  CanvasRenderer,
]);

/** Colours and text styles shared by every chart (mirrors tokens.css). */
export const CHART = {
  accent: "#2f5bea",
  accent2: "#7d9bf2",
  accent3: "#b8c8f8",
  grey: "#d0d5dd",
  text: "#101828",
  textSecondary: "#475467",
  muted: "#98a2b3",
  border: "#e4e7ec",
  warningBg: "rgba(254, 223, 137, 0.25)",
};

const BASE: echarts.EChartsCoreOption = {
  color: [CHART.accent, CHART.accent2, CHART.grey, CHART.accent3],
  textStyle: { fontFamily: "Inter Variable, Inter, -apple-system, sans-serif", color: CHART.text },
  grid: { left: 8, right: 16, top: 28, bottom: 8, containLabel: true },
  tooltip: {
    backgroundColor: "#ffffff",
    borderColor: CHART.border,
    borderWidth: 1,
    textStyle: { color: CHART.text, fontSize: 12 },
    extraCssText: "box-shadow: 0 4px 12px rgba(16,24,40,0.08); border-radius: 6px;",
  },
  legend: {
    top: 0,
    left: 0,
    icon: "roundRect",
    itemWidth: 10,
    itemHeight: 10,
    textStyle: { color: CHART.textSecondary, fontSize: 12 },
  },
};

export const axisStyle = {
  axisLine: { lineStyle: { color: CHART.border } },
  axisTick: { show: false },
  axisLabel: { color: CHART.textSecondary, fontSize: 11 },
  splitLine: { lineStyle: { color: "#f2f4f7" } },
};

export function Chart({
  option,
  height = 280,
  ariaLabel,
}: {
  option: echarts.EChartsCoreOption;
  height?: number;
  ariaLabel: string;
}) {
  const ref = useRef<HTMLDivElement>(null);
  const chart = useRef<echarts.ECharts | null>(null);

  useEffect(() => {
    if (!ref.current) return;
    chart.current = echarts.init(ref.current, undefined, { renderer: "canvas" });
    const observer = new ResizeObserver(() => chart.current?.resize());
    observer.observe(ref.current);
    return () => {
      observer.disconnect();
      chart.current?.dispose();
      chart.current = null;
    };
  }, []);

  useEffect(() => {
    // Merge legend and tooltip one level deep so pages keep the shared styling.
    const merged = {
      ...BASE,
      ...option,
      legend: { ...(BASE.legend as object), ...((option.legend as object) ?? {}) },
      tooltip: { ...(BASE.tooltip as object), ...((option.tooltip as object) ?? {}) },
    };
    if (!option.legend) delete (merged as { legend?: unknown }).legend;
    chart.current?.setOption(merged, { notMerge: true });
  }, [option]);

  return <div ref={ref} style={{ width: "100%", height }} role="img" aria-label={ariaLabel} />;
}

/**
 * Vertical error bars (mean ± std) drawn as a custom series on a category x axis.
 * data: [categoryIndex, low, high] per point.
 */
export function errorBarSeries(
  data: [number, number, number][],
  color: string,
  yAxisIndex = 0,
): Record<string, unknown> {
  return {
    type: "custom",
    yAxisIndex,
    silent: true,
    z: 3,
    data,
    renderItem: (
      _params: unknown,
      api: {
        value: (i: number) => number;
        coord: (p: [number, number]) => [number, number];
        size: (p: [number, number]) => [number, number];
      },
    ) => {
      const x = api.value(0);
      const [cx, low] = api.coord([x, api.value(1)]);
      const [, high] = api.coord([x, api.value(2)]);
      const half = Math.min(6, api.size([1, 0])[0] * 0.12);
      const style = { stroke: color, lineWidth: 1.5 };
      return {
        type: "group",
        children: [
          { type: "line", shape: { x1: cx, y1: low, x2: cx, y2: high }, style },
          { type: "line", shape: { x1: cx - half, y1: low, x2: cx + half, y2: low }, style },
          { type: "line", shape: { x1: cx - half, y1: high, x2: cx + half, y2: high }, style },
        ],
      };
    },
  };
}
