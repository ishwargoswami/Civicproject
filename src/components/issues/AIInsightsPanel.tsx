import React, { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowDownRight,
  ArrowUpRight,
  Clock,
  Loader2,
  MapPin,
  Minus,
  Sparkles,
  TrendingUp,
} from 'lucide-react';
import { aiAPI, AIInsightsResponse } from '../../services/ai';

interface AIInsightsPanelProps {
  initialInsights?: AIInsightsResponse | null;
}

const RISK_BADGE_MAP: Record<string, string> = {
  breached: 'bg-red-500/20 text-red-200 border border-red-500/40',
  high_risk: 'bg-orange-500/20 text-orange-200 border border-orange-500/40',
  watch: 'bg-yellow-500/20 text-yellow-200 border border-yellow-500/40',
  on_track: 'bg-emerald-500/20 text-emerald-200 border border-emerald-500/40',
};

const RISK_LABEL_MAP: Record<string, string> = {
  breached: 'SLA Breached',
  high_risk: 'High Risk (≤24h)',
  watch: 'Watch (≤48h)',
  on_track: 'On Track',
};

const AIInsightsPanel: React.FC<AIInsightsPanelProps> = ({ initialInsights }) => {
  const [insights, setInsights] = useState<AIInsightsResponse | null>(
    initialInsights ?? null,
  );
  const [loading, setLoading] = useState(initialInsights === undefined);
  const [error, setError] = useState('');

  useEffect(() => {
    if (initialInsights !== undefined) {
      return;
    }
    let active = true;
    const load = async () => {
      setLoading(true);
      setError('');
      try {
        const data = await aiAPI.getInsights(30);
        if (active) {
          setInsights(data);
        }
      } catch {
        if (active) {
          setError('Live civic insights are temporarily unavailable.');
        }
      } finally {
        if (active) {
          setLoading(false);
        }
      }
    };
    void load();
    return () => {
      active = false;
    };
  }, [initialInsights]);

  return (
    <section
      aria-label="Live AI Civic Insights"
      className="bg-white/5 border border-white/10 rounded-xl p-4 sm:p-6 space-y-5 min-w-0"
    >
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div className="flex items-center gap-2 min-w-0">
          <Sparkles className="h-5 w-5 text-blue-400 shrink-0" />
          <h3 className="text-lg sm:text-xl font-semibold text-white">
            Live Civic Insights (DB-Backed)
          </h3>
          {insights && (
            <span className="text-[11px] px-2 py-0.5 rounded bg-white/10 text-gray-300 font-mono">
              {insights.model_version}
            </span>
          )}
        </div>
        <span className="text-xs text-gray-400">
          Category trends · Locality hotspots · SLA breach risk
        </span>
      </div>

      {loading && (
        <div className="flex items-center gap-2 text-sm text-gray-300 py-2">
          <Loader2 className="h-4 w-4 animate-spin text-blue-400 shrink-0" />
          <span>Aggregating live issue trends, hotspots, and SLA deadlines...</span>
        </div>
      )}

      {error && !loading && (
        <p role="status" className="text-xs text-amber-300">
          {error}
        </p>
      )}

      {insights && !loading && !insights.has_data && (
        <div className="rounded-lg border border-white/10 bg-black/20 p-4 text-sm text-gray-300 space-y-2">
          <p className="font-medium text-white">No live issue data yet</p>
          <p className="text-xs text-gray-400">
            {insights.empty_state_message ||
              'No civic issues exist in the database yet. Trends, locality hotspots, and SLA risks will appear once reports are submitted.'}
          </p>
        </div>
      )}

      {insights && !loading && insights.has_data && (
        <div className="space-y-5">
          {/* Summary KPIs */}
          <div className="grid grid-cols-2 lg:grid-cols-4 gap-3">
            <div className="rounded-lg border border-white/10 bg-white/5 p-3">
              <p className="text-xs text-gray-400">Total Issues</p>
              <p className="text-xl font-bold text-white mt-0.5">
                {insights.summary.total_issues}
              </p>
            </div>
            <div className="rounded-lg border border-white/10 bg-white/5 p-3">
              <p className="text-xs text-gray-400">Open Queue</p>
              <p className="text-xl font-bold text-blue-300 mt-0.5">
                {insights.summary.open_issues}
              </p>
            </div>
            <div className="rounded-lg border border-red-500/30 bg-red-500/10 p-3">
              <p className="text-xs text-red-200">SLA Breached</p>
              <p className="text-xl font-bold text-red-300 mt-0.5">
                {insights.summary.breached_sla_count}
              </p>
            </div>
            <div className="rounded-lg border border-amber-500/30 bg-amber-500/10 p-3">
              <p className="text-xs text-amber-200">High SLA Risk (≤24h)</p>
              <p className="text-xl font-bold text-amber-300 mt-0.5">
                {insights.summary.at_risk_sla_count}
              </p>
            </div>
          </div>

          <div className="grid grid-cols-1 lg:grid-cols-2 gap-4">
            {/* Category Trends */}
            <div className="rounded-lg border border-white/10 bg-black/20 p-4 space-y-3 min-w-0">
              <p className="text-sm font-medium text-white flex items-center gap-2">
                <TrendingUp className="h-4 w-4 text-blue-400 shrink-0" />
                <span>Category Trends (7d vs prior 7d)</span>
              </p>
              <div className="space-y-2">
                {insights.category_trends.map((cat) => (
                  <div
                    key={cat.slug}
                    className="flex items-center justify-between gap-2 rounded-lg bg-white/5 px-3 py-2 text-xs"
                  >
                    <div className="min-w-0">
                      <p className="text-white font-medium truncate">{cat.name}</p>
                      <p className="text-gray-400">
                        {cat.open_count} open / {cat.total} total · {cat.sla_days}d SLA
                      </p>
                    </div>
                    <div className="flex items-center gap-1 shrink-0 font-mono">
                      {cat.trend === 'rising' && (
                        <span className="inline-flex items-center gap-0.5 text-amber-300">
                          <ArrowUpRight className="h-3.5 w-3.5" />+{cat.delta}
                        </span>
                      )}
                      {cat.trend === 'falling' && (
                        <span className="inline-flex items-center gap-0.5 text-emerald-300">
                          <ArrowDownRight className="h-3.5 w-3.5" />
                          {cat.delta}
                        </span>
                      )}
                      {(cat.trend === 'stable' || cat.trend === 'no_data') && (
                        <span className="inline-flex items-center gap-0.5 text-gray-400">
                          <Minus className="h-3.5 w-3.5" />
                          {cat.trend === 'no_data' ? '0' : 'flat'}
                        </span>
                      )}
                    </div>
                  </div>
                ))}
              </div>
            </div>

            {/* Ward / Locality Hotspots */}
            <div className="rounded-lg border border-white/10 bg-black/20 p-4 space-y-3 min-w-0">
              <p className="text-sm font-medium text-white flex items-center gap-2">
                <MapPin className="h-4 w-4 text-purple-400 shrink-0" />
                <span>Locality Hotspots</span>
              </p>
              {insights.locality_hotspots.length === 0 ? (
                <p className="text-xs text-gray-400">
                  No area/locality tags have been provided on issues yet.
                </p>
              ) : (
                <div className="space-y-2">
                  {insights.locality_hotspots.map((spot) => (
                    <div
                      key={spot.locality}
                      className="flex items-center justify-between gap-2 rounded-lg bg-white/5 px-3 py-2 text-xs"
                    >
                      <div className="min-w-0">
                        <p className="text-white font-medium truncate">
                          {spot.locality}
                        </p>
                        <p className="text-gray-400 truncate">
                          Top: {spot.top_category_label} · {spot.total_supporters} supporters
                        </p>
                      </div>
                      <div className="text-right shrink-0">
                        <p className="text-white font-semibold">
                          {spot.open_count} open
                        </p>
                        {spot.breached_count > 0 && (
                          <p className="text-red-300 text-[11px]">
                            {spot.breached_count} breached
                          </p>
                        )}
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* SLA Breach Risk Queue */}
          <div className="rounded-lg border border-white/10 bg-black/20 p-4 space-y-3 min-w-0">
            <p className="text-sm font-medium text-white flex items-center gap-2">
              <Clock className="h-4 w-4 text-amber-400 shrink-0" />
              <span>SLA Breach Risk Watchlist</span>
            </p>
            {insights.sla_breach_risk.at_risk_issues.length === 0 ? (
              <p className="text-xs text-gray-400">
                No open issues are currently past or within 48 hours of their SLA deadline.
              </p>
            ) : (
              <div className="space-y-2">
                {insights.sla_breach_risk.at_risk_issues.map((item) => (
                  <Link
                    key={item.id}
                    to={`/dashboard/issues/${item.id}`}
                    className="flex flex-col sm:flex-row sm:items-center justify-between gap-2 rounded-lg bg-white/5 hover:bg-white/10 border border-white/10 px-3 py-2.5 transition-colors"
                  >
                    <div className="min-w-0 flex-1">
                      <div className="flex flex-wrap items-center gap-2 mb-0.5">
                        <span className="text-xs font-mono text-gray-400">
                          {item.short_ref}
                        </span>
                        <span
                          className={`text-[11px] px-2 py-0.5 rounded-full font-medium ${
                            RISK_BADGE_MAP[item.risk_level] || RISK_BADGE_MAP.watch
                          }`}
                        >
                          {RISK_LABEL_MAP[item.risk_level] || item.risk_level}
                        </span>
                        <span className="text-[11px] text-gray-400">
                          {item.area}
                        </span>
                      </div>
                      <p className="text-sm text-white font-medium truncate">
                        {item.title}
                      </p>
                    </div>
                    <div className="text-xs text-gray-300 shrink-0 flex items-center gap-1.5">
                      <AlertTriangle className="h-3.5 w-3.5 text-amber-400 shrink-0" />
                      <span>
                        {item.hours_remaining < 0
                          ? `${Math.abs(Math.round(item.hours_remaining))}h overdue`
                          : `${Math.round(item.hours_remaining)}h left`}
                      </span>
                    </div>
                  </Link>
                ))}
              </div>
            )}
          </div>

          <p className="text-[11px] text-gray-500">{insights.note}</p>
        </div>
      )}
    </section>
  );
};

export default AIInsightsPanel;
