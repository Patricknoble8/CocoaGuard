"use client";

import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";

import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import { CHART_COLORS } from "@/lib/chart-colors";
import type {
  DashboardAnalytics,
  DiseaseCountDatum,
  HealthRatioDatum,
  ScanTrendDatum,
} from "@/types/dashboard";

type DashboardChartsProps = Pick<
  DashboardAnalytics,
  "healthRatio" | "diseaseCounts" | "scanTrend"
>;

const tooltipStyle = {
  borderRadius: "8px",
  border: "1px solid oklch(0.9 0.02 120)",
  fontSize: "12px",
};

function HealthRatioChart({ data }: { data: HealthRatioDatum[] }) {
  return (
    <ResponsiveContainer width="100%" height={280}>
      <PieChart>
        <Pie
          data={data}
          dataKey="value"
          nameKey="name"
          cx="50%"
          cy="50%"
          innerRadius={60}
          outerRadius={95}
          paddingAngle={3}
          label={({ name, percent }) =>
            `${name} ${((percent ?? 0) * 100).toFixed(0)}%`
          }
        >
          {data.map((entry) => (
            <Cell key={entry.name} fill={entry.fill} />
          ))}
        </Pie>
        <Tooltip contentStyle={tooltipStyle} />
        <Legend />
      </PieChart>
    </ResponsiveContainer>
  );
}

function DiseaseBarChart({ data }: { data: DiseaseCountDatum[] }) {
  return (
    <ResponsiveContainer width="100%" height={280}>
      <BarChart data={data} margin={{ top: 8, right: 8, left: -16, bottom: 0 }}>
        <CartesianGrid strokeDasharray="3 3" className="stroke-border/60" />
        <XAxis
          dataKey="disease"
          tick={{ fontSize: 11 }}
          tickLine={false}
          axisLine={false}
        />
        <YAxis tick={{ fontSize: 11 }} tickLine={false} axisLine={false} />
        <Tooltip contentStyle={tooltipStyle} />
        <Bar dataKey="count" radius={[6, 6, 0, 0]}>
          {data.map((entry) => (
            <Cell key={entry.disease} fill={entry.fill} />
          ))}
        </Bar>
      </BarChart>
    </ResponsiveContainer>
  );
}

function ScanTrendChart({ data }: { data: ScanTrendDatum[] }) {
  return (
    <ResponsiveContainer width="100%" height={280}>
      <LineChart
        data={data}
        margin={{ top: 8, right: 8, left: -16, bottom: 0 }}
      >
        <CartesianGrid strokeDasharray="3 3" className="stroke-border/60" />
        <XAxis
          dataKey="label"
          tick={{ fontSize: 11 }}
          tickLine={false}
          axisLine={false}
        />
        <YAxis tick={{ fontSize: 11 }} tickLine={false} axisLine={false} />
        <Tooltip contentStyle={tooltipStyle} />
        <Line
          type="monotone"
          dataKey="scans"
          stroke={CHART_COLORS.primary}
          strokeWidth={2.5}
          dot={{ r: 4, fill: CHART_COLORS.primary }}
          activeDot={{ r: 6 }}
        />
      </LineChart>
    </ResponsiveContainer>
  );
}

export function DashboardCharts({
  healthRatio,
  diseaseCounts,
  scanTrend,
}: DashboardChartsProps) {
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card>
        <CardHeader>
          <CardTitle>Healthy vs diseased</CardTitle>
          <CardDescription>
            Share of scans classified as healthy or showing disease symptoms.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <HealthRatioChart data={healthRatio} />
        </CardContent>
      </Card>

      <Card>
        <CardHeader>
          <CardTitle>Disease breakdown</CardTitle>
          <CardDescription>
            Detection counts by disease type across all scans.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <DiseaseBarChart data={diseaseCounts} />
        </CardContent>
      </Card>

      <Card className="lg:col-span-2">
        <CardHeader>
          <CardTitle>Scans this week</CardTitle>
          <CardDescription>
            Daily leaf scan volume over the last seven days.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <ScanTrendChart data={scanTrend} />
        </CardContent>
      </Card>
    </div>
  );
}
