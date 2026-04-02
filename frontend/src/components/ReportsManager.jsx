import React, { useState, useEffect } from 'react';
import { jsPDF } from 'jspdf';
import {
    FileText, Send, Download, X, AlertTriangle, CheckCircle,
    Clock, Search, Filter, Shield, Calendar, ChevronRight,
    Activity, TrendingUp, Hash, Server, AlertCircle, ExternalLink
} from 'lucide-react';
import { BACKEND_URL } from '../constants';

// ─── Utility ───────────────────────────────────────────────────────────────────
const safe = (val, fallback = 'N/A') => {
    if (val === null || val === undefined) return fallback;
    const s = String(val).trim();
    return s.length ? s : fallback;
};

const toList = (value) => {
    if (!value) return [];
    if (Array.isArray(value)) return value.map(v => valueToText(v)).filter(Boolean);
    if (typeof value === 'string') return value.split(/\n|•|-\s+/).map(v => v.trim()).filter(Boolean);
    if (typeof value === 'object') {
        return Object.entries(value)
            .map(([k, v]) => {
                const text = valueToText(v);
                return text ? `${humanizeKey(k)}: ${text}` : '';
            })
            .filter(Boolean);
    }
    return [safe(value)];
};

const extractJsonFromText = (text) => {
    const trimmed = String(text || '').trim();
    if (!trimmed) return null;
    const fence = trimmed.match(/```(?:json)?\s*([\s\S]*?)```/i);
    let candidate = fence ? fence[1].trim() : trimmed;
    if (!candidate) return null;
    const tryParse = (chunk) => {
        try { return JSON.parse(chunk); } catch { return null; }
    };
    if ((candidate.startsWith('{') && candidate.endsWith('}')) || (candidate.startsWith('[') && candidate.endsWith(']'))) {
        const parsed = tryParse(candidate);
        if (parsed) return parsed;
    }
    const firstCurly = candidate.indexOf('{');
    const lastCurly = candidate.lastIndexOf('}');
    if (firstCurly !== -1 && lastCurly > firstCurly) {
        const parsed = tryParse(candidate.slice(firstCurly, lastCurly + 1));
        if (parsed) return parsed;
    }
    const firstBracket = candidate.indexOf('[');
    const lastBracket = candidate.lastIndexOf(']');
    if (firstBracket !== -1 && lastBracket > firstBracket) {
        const parsed = tryParse(candidate.slice(firstBracket, lastBracket + 1));
        if (parsed) return parsed;
    }
    return null;
};

const extractFieldFromText = (text, field) => {
    if (!text || !field) return '';
    const pattern = new RegExp(`\"${field}\"\\s*:\\s*\"([\\s\\S]*?)\"`, 'i');
    const match = String(text).match(pattern);
    if (!match) return '';
    return match[1].replace(/\\n/g, ' ').replace(/\\t/g, ' ').trim();
};

const parseRca = (value) => {
    if (!value) return { raw: '' };
    if (typeof value === 'object') return { parsed: value, raw: JSON.stringify(value) };
    const text = String(value).trim();
    const parsed = extractJsonFromText(text);
    if (parsed) return { parsed, raw: text };
    return { raw: text };
};

const humanizeKey = (key) => {
    const cleaned = String(key || '')
        .replace(/[_\-]+/g, ' ')
        .replace(/([a-z])([A-Z])/g, '$1 $2')
        .trim();
    return cleaned.replace(/\b\w/g, (c) => c.toUpperCase());
};

const valueToText = (value, depth = 0) => {
    if (value === null || value === undefined) return '';
    if (typeof value === 'string' || typeof value === 'number' || typeof value === 'boolean') {
        return String(value).trim();
    }
    if (Array.isArray(value)) {
        return value.map(v => valueToText(v, depth + 1)).filter(Boolean).join('; ');
    }
    if (typeof value === 'object') {
        const preferred = ['summary', 'message', 'detail', 'details', 'reason', 'root_cause'];
        for (const key of preferred) {
            if (value[key]) return valueToText(value[key], depth + 1);
        }
        if (depth > 1) return '';
        return Object.entries(value)
            .map(([k, v]) => {
                const text = valueToText(v, depth + 1);
                return text ? `${humanizeKey(k)}: ${text}` : '';
            })
            .filter(Boolean)
            .join('; ');
    }
    return '';
};

const extractAlertSignal = (description) => {
    const text = safe(description, '');
    if (!text) return {};
    const valueMatch = text.match(/datapoints\s*\[\s*([0-9.]+)\s*\(([^)]+)\)\s*\]/i);
    const thresholdMatch = text.match(/threshold\s*\(([^)]+)\)/i);
    const evalMatch = text.match(/Threshold Crossed:\s*(\d+)\s*out of the last\s*(\d+)\s*datapoints/i);
    const compMatch = text.match(/was\s+(.+?)\s+to the threshold/i);
    return {
        latest_value: valueMatch ? valueMatch[1] : null,
        latest_time: valueMatch ? valueMatch[2] : null,
        threshold: thresholdMatch ? thresholdMatch[1] : null,
        evaluation: evalMatch ? `${evalMatch[1]} of ${evalMatch[2]} datapoints` : null,
        comparison: compMatch ? compMatch[1] : null,
    };
};

// ─── Status helpers ────────────────────────────────────────────────────────────
const severityConfig = {
    critical: { bg: 'rgba(239,68,68,0.12)', color: '#f87171' },
    high:     { bg: 'rgba(249,115,22,0.12)', color: '#fb923c' },
    moderate: { bg: 'rgba(234,179,8,0.12)',  color: '#facc15' },
    low:      { bg: 'rgba(34,197,94,0.12)',  color: '#4ade80' },
};

const SeverityBadge = ({ severity }) => {
    const cfg = severityConfig[severity?.toLowerCase()] || { bg: 'rgba(148,163,184,0.1)', color: '#94a3b8' };
    return (
        <span style={{ ...S.badge, background: cfg.bg, color: cfg.color }}>
            {severity || 'Unknown'}
        </span>
    );
};

const StatusChip = ({ status }) => {
    const isOpen = status?.toLowerCase() === 'open';
    return (
        <span style={{ ...S.badge, background: isOpen ? 'rgba(249,115,22,0.12)' : 'rgba(34,197,94,0.12)', color: isOpen ? '#fb923c' : '#4ade80' }}>
            {isOpen ? <Clock size={10} style={{ marginRight: 4 }} /> : <CheckCircle size={10} style={{ marginRight: 4 }} />}
            {status?.toUpperCase()}
        </span>
    );
};

const ConfidenceBar = ({ score = 0 }) => {
    const pct = Math.round(score * 100);
    const color = pct >= 70 ? '#4ade80' : pct >= 50 ? '#facc15' : '#f87171';
    return (
        <div style={S.confWrap}>
            <div style={{ ...S.confBar, background: `${color}18` }}>
                <div style={{ ...S.confFill, width: `${pct}%`, background: color }} />
            </div>
            <span style={{ color, fontSize: 12, fontWeight: 700, minWidth: 36 }}>{pct}%</span>
        </div>
    );
};

// ─── PDF Generator ─────────────────────────────────────────────────────────────
const generatePDF = (incident) => {
    const doc = new jsPDF({ unit: 'mm', format: 'a4' });
    const PW = doc.internal.pageSize.getWidth();
    const PH = doc.internal.pageSize.getHeight();
    const M = 18;         // margin
    const CW = PW - M * 2; // content width
    let y = 0;

    const rca = parseRca(incident?.rca_result);
    const parsedIsArray = Array.isArray(rca.parsed);
    const parsed = (!parsedIsArray && rca.parsed) ? rca.parsed : {};
    const payload = incident?.alert_payload || {};
    const labels = payload.labels || {};
    const annotations = payload.annotations || {};
    const signal = extractAlertSignal(annotations.description || annotations.summary || '');
    const usedKeys = new Set();
    const rcaBlock = parsed?.root_cause_analysis || parsed?.rootCauseAnalysis || parsed?.rca_analysis || null;
    const rcaFindings = rcaBlock?.findings || parsed?.findings || null;
    const rcaEvidenceSummary = rcaFindings?.metrics_evidence_summary || rcaFindings?.evidence || null;
    const rcaObservations = rcaFindings?.observations || rcaFindings?.notes || null;
    const rcaClassification = rcaBlock?.error_classification || null;

    if (rcaBlock) usedKeys.add('root_cause_analysis');
    if (parsed?.actionable_solutions) usedKeys.add('actionable_solutions');
    if (parsed?.flowcharts) usedKeys.add('flowcharts');
    if (parsed?.flowchart) usedKeys.add('flowchart');

    const rawLooksJson = typeof rca.raw === 'string' && rca.raw.trim().startsWith('{');
    const pickValue = (keys) => {
        for (const key of keys) {
            if (parsed && Object.prototype.hasOwnProperty.call(parsed, key) && parsed[key]) {
                usedKeys.add(key);
                return parsed[key];
            }
        }
        return null;
    };

    const actionSteps = Array.isArray(parsed?.actionable_solutions?.steps)
        ? parsed.actionable_solutions.steps.map((step) => {
            const action = safe(step?.action, '');
            const desc = safe(step?.description, '');
            if (action && desc) return `${action} — ${desc}`;
            return action || desc;
        }).filter(Boolean)
        : [];

    const summaryCandidate =
        pickValue(['executive_summary', 'summary', 'analysis', 'definitive_root_cause']) ||
        rcaBlock?.definitive_root_cause ||
        pickValue(['root_cause', 'likely_root_cause', 'primary_cause']) ||
        valueToText(rcaBlock?.conclusion) ||
        null;
    const summaryText = valueToText(summaryCandidate);

    const rootCause = valueToText(
        pickValue(['root_cause', 'primary_cause', 'likely_root_cause', 'definitive_root_cause']) ||
        rcaBlock?.definitive_root_cause
    );
    const impactText = valueToText(pickValue(['impact', 'customer_impact', 'blast_radius']));
    const actions = parsedIsArray
        ? rca.parsed.map(v => valueToText(v)).filter(Boolean)
        : toList(
            pickValue(['suggested_actions', 'recommendations', 'next_steps', 'remediation']) ||
            parsed.actions ||
            actionSteps
        );

    const contributing = toList(
        pickValue(['contributing_factors', 'contributors']) ||
        rcaObservations
    );
    const evidenceLines = toList(
        pickValue(['evidence', 'supporting_evidence', 'signals']) ||
        rcaEvidenceSummary
    );
    const openQuestions = toList(pickValue(['open_questions', 'unknowns', 'risks']));
    const timelineEntries = toList(pickValue(['timeline', 'event_timeline', 'events']));
    const confidencePct = Math.round((incident?.confidence_score || 0) * 100);
    const skipKeys = new Set([
        'flowcharts',
        'flowchart',
        'mermaid',
        'diagram',
        'debugging_flowchart',
        'comprehensive_debugging_flowchart',
        'clean_error_flow_chart',
        'clean_error_flowchart',
        'system_flowchart'
    ]);
    const readableExtras = parsed && typeof parsed === 'object' && !parsedIsArray
        ? Object.entries(parsed)
            .filter(([key, value]) => {
                if (usedKeys.has(key)) return false;
                if (value === null || value === undefined) return false;
                const lowered = String(key).toLowerCase();
                if (skipKeys.has(lowered)) return false;
                if (/^\d+$/.test(key)) return false;
                return true;
            })
            .map(([key, value]) => {
                const text = valueToText(value);
                if (!text) return '';
                if (text.includes('```') || text.toLowerCase().includes('mermaid')) return '';
                const clipped = text.length > 400 ? `${text.slice(0, 400)}…` : text;
                return `${humanizeKey(key)}: ${clipped}`;
            })
            .filter(Boolean)
        : [];

    let fallbackSummary = '';
    if (!summaryText) {
        fallbackSummary =
            valueToText(rcaBlock?.conclusion) ||
            (rca?.raw ? extractFieldFromText(rca.raw, 'definitive_root_cause') : '') ||
            (rca?.raw ? extractFieldFromText(rca.raw, 'root_cause') : '') ||
            (rca?.raw ? extractFieldFromText(rca.raw, 'summary') : '') ||
            '';
    }

    // ── Helpers ──
    const addPageIfNeeded = (h) => {
        if (y + h > PH - M) { doc.addPage(); y = M; }
    };

    const text = (str, x, yPos, opts = {}) => {
        doc.setFont('helvetica', opts.bold ? 'bold' : 'normal');
        doc.setFontSize(opts.size || 10);
        doc.setTextColor(...(opts.color || [50, 55, 65]));
        doc.text(str, x, yPos, opts);
    };

    const wrappedText = (str, size = 9.5, color = [80, 88, 100], bold = false, indent = 0) => {
        const normalized = safe(str, '');
        if (!normalized) return;
        doc.setFont('helvetica', bold ? 'bold' : 'normal');
        doc.setFontSize(size);
        doc.setTextColor(...color);
        const lines = doc.splitTextToSize(normalized, CW - indent);
        addPageIfNeeded(lines.length * 5 + 3);
        doc.text(lines, M + indent, y);
        y += lines.length * 5 + 3;
    };

    const sectionTitle = (title, color = [30, 36, 50]) => {
        addPageIfNeeded(14);
        y += 4;
        doc.setFont('helvetica', 'bold');
        doc.setFontSize(9);
        doc.setTextColor(120, 130, 150);
        doc.text(title.toUpperCase(), M, y);
        y += 5;
        doc.setDrawColor(220, 225, 235);
        doc.setLineWidth(0.3);
        doc.line(M, y, PW - M, y);
        y += 6;
    };

    const kv = (label, value) => {
        if (!value || value === 'N/A') return;
        const line = safe(value);
        const full = `${label}: ${line}`;
        const lines = doc.splitTextToSize(full, CW);
        addPageIfNeeded(lines.length * 5 + 2);
        doc.setFont('helvetica', 'bold');
        doc.setFontSize(9.5);
        doc.setTextColor(100, 110, 125);
        // label portion
        const lw = doc.getTextWidth(`${label}: `);
        doc.text(`${label}: `, M, y);
        doc.setFont('helvetica', 'normal');
        doc.setTextColor(40, 48, 60);
        // value on same line
        const valuePart = doc.splitTextToSize(line, CW - lw);
        doc.text(valuePart[0], M + lw, y);
        if (valuePart.length > 1) {
            y += 5;
            const rest = doc.splitTextToSize(valuePart.slice(1).join(' '), CW);
            addPageIfNeeded(rest.length * 5);
            doc.setFont('helvetica', 'normal');
            doc.setTextColor(40, 48, 60);
            doc.text(rest, M, y);
            y += rest.length * 5;
        }
        y += 6;
    };

    const bulletItem = (item, idx) => {
        const str = safe(item, '');
        if (!str) return;
        const numStr = `${idx + 1}.`;
        const lines = doc.splitTextToSize(str, CW - 8);
        addPageIfNeeded(lines.length * 5 + 2);
        doc.setFont('helvetica', 'bold');
        doc.setFontSize(9.5);
        doc.setTextColor(99, 102, 241);
        doc.text(numStr, M, y);
        doc.setFont('helvetica', 'normal');
        doc.setTextColor(40, 48, 60);
        doc.text(lines, M + 7, y);
        y += lines.length * 5 + 3;
    };

    const pillBox = (label, value, x, yPos, w, accentR, accentG, accentB) => {
        doc.setFillColor(accentR, accentG, accentB, 0.08);
        doc.setFillColor(accentR + (255 - accentR) * 0.9, accentG + (255 - accentG) * 0.9, accentB + (255 - accentB) * 0.9);
        doc.roundedRect(x, yPos, w, 17, 2, 2, 'F');
        doc.setDrawColor(accentR, accentG, accentB);
        doc.setLineWidth(0.4);
        doc.roundedRect(x, yPos, w, 17, 2, 2);
        doc.setFont('helvetica', 'normal');
        doc.setFontSize(7.5);
        doc.setTextColor(100, 110, 130);
        doc.text(label, x + 4, yPos + 6);
        doc.setFont('helvetica', 'bold');
        doc.setFontSize(12);
        doc.setTextColor(accentR, accentG, accentB);
        doc.text(value, x + 4, yPos + 14);
    };

    // ═══════════════════════════════════════════
    // PAGE 1 HEADER — navy + accent stripe
    // ═══════════════════════════════════════════
    doc.setFillColor(12, 17, 32);
    doc.rect(0, 0, PW, 38, 'F');

    // left accent bar
    doc.setFillColor(99, 102, 241);
    doc.rect(0, 0, 4, 38, 'F');

    // title
    doc.setFont('helvetica', 'bold');
    doc.setFontSize(15);
    doc.setTextColor(245, 248, 255);
    doc.text('INCIDENT BRIEF (AI)', M, 17);

    doc.setFont('helvetica', 'normal');
    doc.setFontSize(8.5);
    doc.setTextColor(100, 115, 145);
    doc.text('AI-powered incident summary  ·  triage-focused, not a definitive RCA', M, 26);

    // status badge top right
    const status = safe(incident?.status, 'open').toUpperCase();
    const isOpen = status === 'OPEN';
    const badgeR = isOpen ? 249 : 34, badgeG = isOpen ? 115 : 197, badgeB = isOpen ? 22 : 94;
    const bw = 24;
    const bx = PW - M - bw;
    doc.setFillColor(badgeR + (255 - badgeR) * 0.8, badgeG + (255 - badgeG) * 0.8, badgeB + (255 - badgeB) * 0.8);
    doc.roundedRect(bx, 12, bw, 9, 1.5, 1.5, 'F');
    doc.setFont('helvetica', 'bold');
    doc.setFontSize(7);
    doc.setTextColor(badgeR, badgeG, badgeB);
    doc.text(status, bx + bw / 2, 18, { align: 'center' });

    y = 48;

    // ── Metric pills row ──
    const pillW = (CW - 8) / 3;
    const confColor = confidencePct >= 70 ? [34, 197, 94] : confidencePct >= 50 ? [234, 179, 8] : [239, 68, 68];
    pillBox('AI Confidence', `${confidencePct}%`, M, y, pillW, ...confColor);
    pillBox('Priority', safe(incident?.priority, 'P2'), M + pillW + 4, y, pillW, 99, 102, 241);
    pillBox('Severity', safe(incident?.severity, 'Moderate'), M + (pillW + 4) * 2, y, pillW, 249, 115, 22);
    y += 26;

    // ── Incident overview ──
    sectionTitle('Incident Overview');
    kv('Incident ID', incident?.id);
    kv('Alert Name', incident?.alert_name);
    kv('Service', incident?.service);
    kv('Status', incident?.status);
    kv('Priority', incident?.priority);
    kv('Severity', incident?.severity);
    kv('Detected At', incident?.timestamp ? new Date(incident.timestamp).toLocaleString() : null);
    if (incident?.closed_at) kv('Resolved At', new Date(incident.closed_at).toLocaleString());

    // ── Alert context ──
    sectionTitle('Alert Context');
    kv('Summary', annotations.summary);
    kv('Description', annotations.description);
    if (labels.region)   kv('Region', labels.region);
    if (labels.account)  kv('Account', labels.account);
    if (labels.cluster)  kv('Cluster', labels.cluster);
    if (labels.resource) kv('Resource', labels.resource);
    if (rcaClassification) {
        sectionTitle('Classification');
        kv('Type', rcaClassification.type);
        kv('Severity', rcaClassification.severity);
        kv('Service', rcaClassification.service);
        kv('Account', rcaClassification.account);
    }

    // ── Signal details ──
    if (signal.latest_value || signal.threshold || signal.evaluation) {
        sectionTitle('Signal Details');
        if (signal.latest_value) kv('Latest Datapoint', `${signal.latest_value}${signal.latest_time ? ` at ${signal.latest_time}` : ''}`);
        if (signal.threshold) kv('Threshold', signal.threshold);
        if (signal.comparison) kv('Comparison', signal.comparison);
        if (signal.evaluation) kv('Evaluation', signal.evaluation);
    }

    // ── Findings ──
    sectionTitle('Analysis Summary');
    if (summaryText) {
        wrappedText(summaryText, 9.5, [40, 48, 60]);
        y += 2;
    } else if (fallbackSummary) {
        wrappedText(fallbackSummary, 9.5, [40, 48, 60]);
        y += 2;
    } else if (readableExtras.length > 0) {
        readableExtras.slice(0, 6).forEach((line, i) => bulletItem(line, i));
        y += 2;
    } else if (annotations.description) {
        wrappedText(annotations.description, 9.5, [40, 48, 60]);
        y += 2;
    } else {
        wrappedText('No RCA summary available for this incident yet.', 9.5, [100, 110, 130]);
        y += 2;
    }
    if (rootCause) {
        kv('Likely Root Cause', rootCause);
    }

    if (impactText) {
        sectionTitle('Impact & Scope');
        wrappedText(impactText, 9.5, [40, 48, 60]);
    }

    if (contributing.length > 0) {
        sectionTitle('Contributing Factors');
        contributing.slice(0, 8).forEach((e, i) => bulletItem(e, i));
    }

    // ── Evidence ──
    if (evidenceLines.length > 0) {
        sectionTitle('Evidence Highlights');
        evidenceLines.slice(0, 8).forEach((e, i) => bulletItem(e, i));
    }

    // ── Actions ──
    sectionTitle('Recommended Actions');
    const actionItems = actions.length > 0 ? actions.slice(0, 10) : [
        'Verify alert conditions and current service health.',
        'Review recent deployments and configuration changes.',
        'Inspect application logs for the impacted service.',
        'Confirm downstream dependency health and resource saturation.',
    ];
    actionItems.forEach((a, i) => bulletItem(a, i));

    if (openQuestions.length > 0) {
        sectionTitle('Open Questions');
        openQuestions.slice(0, 6).forEach((e, i) => bulletItem(e, i));
    }

    if (timelineEntries.length > 0) {
        sectionTitle('Timeline');
        timelineEntries.slice(0, 8).forEach((e, i) => bulletItem(e, i));
    }

    if (summaryText && readableExtras.length > 0) {
        sectionTitle('Additional Details');
        readableExtras.slice(0, 8).forEach((line, i) => bulletItem(line, i));
    }

    // ── Disclaimer ──
    sectionTitle('Notes & Assumptions');
    wrappedText(
        'This report is generated automatically from alert telemetry and AI analysis. ' +
        'It is intended for triage purposes and may not represent the definitive root cause.',
        9, [100, 110, 130]
    );

    // ── Footer on every page ──
    const totalPages = doc.getNumberOfPages();
    for (let i = 1; i <= totalPages; i++) {
        doc.setPage(i);
        // bottom rule
        doc.setDrawColor(220, 225, 235);
        doc.setLineWidth(0.3);
        doc.line(M, PH - 12, PW - M, PH - 12);
        doc.setFont('helvetica', 'normal');
        doc.setFontSize(7.5);
        doc.setTextColor(160, 168, 180);
        doc.text('RCA AI Platform  ·  Automated Analysis', M, PH - 7);
        doc.text(`Page ${i} of ${totalPages}`, PW - M, PH - 7, { align: 'right' });
    }

    doc.save(`Incident-Brief-${incident?.id?.slice(0, 8) || 'report'}.pdf`);
};

// ─── RCA Viewer ────────────────────────────────────────────────────────────────
const RcaViewer = ({ rcaResult }) => {
    const { parsed, raw } = parseRca(rcaResult);

    if (!parsed && !raw) {
        return <span style={{ color: '#475569', fontSize: 13 }}>No analysis available.</span>;
    }

    if (!parsed) {
        return <p style={{ margin: 0, color: '#94a3b8', fontSize: 13, lineHeight: 1.65 }}>{raw}</p>;
    }

    // LLM returned a flat array of recommendations
    if (Array.isArray(parsed)) {
        const items = parsed.map(v => valueToText(v)).filter(Boolean);
        return (
            <div>
                <div style={S.rcaSubHead}>Recommendations</div>
                <ol style={{ margin: 0, paddingLeft: 18 }}>
                    {items.map((item, i) => (
                        <li key={i} style={{ color: '#cbd5e1', fontSize: 13, lineHeight: 1.65, marginBottom: 6 }}>{item}</li>
                    ))}
                </ol>
            </div>
        );
    }

    const rcaBlock = parsed.root_cause_analysis || parsed.rootCauseAnalysis || null;
    const classification = rcaBlock?.error_classification || null;
    const findings = rcaBlock?.findings || parsed.findings || null;
    const conclusion = rcaBlock?.conclusion || parsed.conclusion || null;
    const solutions = parsed.actionable_solutions || null;

    const pill = (label, value) => value ? (
        <span key={label} style={S.rcaPill}>
            <span style={{ color: '#64748b' }}>{label}:</span> {value}
        </span>
    ) : null;

    const KVRow = ({ label, val }) => {
        const text = valueToText(val);
        if (!text || text.includes('```') || text.toLowerCase().includes('mermaid')) return null;
        return (
            <div style={S.rcaKvRow}>
                <span style={S.rcaKvLabel}>{humanizeKey(label)}</span>
                <span style={S.rcaKvValue}>{text}</span>
            </div>
        );
    };

    const SectionHead = ({ title }) => (
        <div style={S.rcaSubHead}>{title}</div>
    );

    const renderSolutions = (sols) => {
        if (!sols || typeof sols !== 'object' || Array.isArray(sols)) return null;
        const items = Object.values(sols)
            .filter(v => v && typeof v === 'object')
            .map(v => {
                const task = v.task || v.action || '';
                const details = v.details || v.description || '';
                return task && details ? `${task} — ${details}` : task || details;
            })
            .filter(Boolean);
        if (!items.length) return null;
        return (
            <ol style={{ margin: 0, paddingLeft: 18 }}>
                {items.map((item, i) => (
                    <li key={i} style={{ color: '#cbd5e1', fontSize: 13, lineHeight: 1.65, marginBottom: 6 }}>{item}</li>
                ))}
            </ol>
        );
    };

    const hasStructured = classification || findings || conclusion || solutions;

    return (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 16 }}>
            {classification && (
                <div>
                    <SectionHead title="Classification" />
                    <div style={{ display: 'flex', gap: 7, flexWrap: 'wrap' }}>
                        {pill('Type', classification.type)}
                        {pill('Severity', classification.severity)}
                        {pill('Service', classification.service)}
                        {pill('Account', classification.account_id || classification.account)}
                    </div>
                </div>
            )}

            {findings && (
                <div>
                    <SectionHead title="Key Findings" />
                    <div style={{ display: 'flex', flexDirection: 'column', gap: 2 }}>
                        {Object.entries(findings).map(([k, v]) => <KVRow key={k} label={k} val={v} />)}
                    </div>
                </div>
            )}

            {conclusion && (
                <div>
                    <SectionHead title="Conclusion" />
                    <p style={{ margin: 0, color: '#94a3b8', fontSize: 13, lineHeight: 1.65 }}>
                        {valueToText(conclusion)}
                    </p>
                </div>
            )}

            {solutions && (
                <div>
                    <SectionHead title="Actionable Solutions" />
                    {renderSolutions(solutions)}
                </div>
            )}

            {!hasStructured && (
                <p style={{ margin: 0, color: '#94a3b8', fontSize: 13, lineHeight: 1.65 }}>
                    {valueToText(parsed) || raw}
                </p>
            )}
        </div>
    );
};

// ─── Main Component ────────────────────────────────────────────────────────────
const ReportsManager = ({ user, initialIncidentId }) => {
    const [incidents, setIncidents] = useState([]);
    const [loading, setLoading] = useState(true);
    const [selected, setSelected] = useState(null);
    const [searchTerm, setSearchTerm] = useState('');
    const [statusFilter, setStatusFilter] = useState('all');
    const [timeFilter, setTimeFilter] = useState('all');
    const [notification, setNotification] = useState(null);
    const isAdmin = user?.role === 'admin';

    const authHeaders = { 'Authorization': `Bearer ${user?.access_token}` };

    useEffect(() => {
        const fetchIncidents = async () => {
            if (!user?.access_token) return;
            setLoading(true);
            try {
                const res = await fetch(`${BACKEND_URL}/api/incidents?time=${timeFilter}`, { headers: authHeaders });
                const data = await res.json();
                setIncidents(Array.isArray(data) ? data : []);
            } catch { showNotification('Error', 'Failed to load incidents', 'error'); }
            finally { setLoading(false); }
        };
        fetchIncidents();
    }, [timeFilter]);

    useEffect(() => {
        if (initialIncidentId && incidents.length > 0) {
            const inc = incidents.find(i => i.id === initialIncidentId);
            if (inc) setSelected(inc);
        }
    }, [initialIncidentId, incidents]);

    const showNotification = (title, message, type) => {
        setNotification({ title, message, type });
        setTimeout(() => setNotification(null), 3000);
    };

    const handleSendAlert = async (e, id) => {
        e.stopPropagation();
        try {
            await fetch(`${BACKEND_URL}/api/incidents/${id}/send-alert`, {
                method: 'POST',
                headers: { 'Content-Type': 'application/json', ...authHeaders },
                body: JSON.stringify({ user: `${user.firstName} ${user.lastName}` }),
            });
            showNotification('Sent', 'Alert broadcasted to all channels', 'success');
        } catch { showNotification('Error', 'Failed to send alert', 'error'); }
    };

    const filtered = incidents.filter(i => {
        const q = searchTerm.toLowerCase();
        const matchSearch = !q || i.alert_name?.toLowerCase().includes(q) || i.id?.toLowerCase().includes(q) || i.service?.toLowerCase().includes(q);
        const matchStatus = statusFilter === 'all' || i.status === statusFilter;
        return matchSearch && matchStatus;
    });

    const totals = {
        open: incidents.filter(i => i.status === 'open').length,
        closed: incidents.filter(i => i.status === 'closed').length,
        critical: incidents.filter(i => ['P0', 'critical'].includes(i.priority)).length,
        avgConf: incidents.length ? Math.round((incidents.reduce((a, c) => a + (c.confidence_score || 0), 0) / incidents.length) * 100) : 0,
    };

    return (
        <div style={S.root}>
            {/* ── Header ── */}
            <header style={S.header}>
                <div style={S.headerLeft}>
                    <div style={S.headerIcon}><FileText size={18} color="#818cf8" /></div>
                    <div>
                        <h1 style={S.headerTitle}>Reports Center</h1>
                        <p style={S.headerSub}>AI-generated incident analysis</p>
                    </div>
                </div>
                <div style={S.controls}>
                    <div style={S.searchBox}>
                        <Search size={13} color="#64748b" />
                        <input style={S.searchInput} placeholder="Search incidents…" value={searchTerm} onChange={e => setSearchTerm(e.target.value)} />
                    </div>
                    <select style={S.select} value={statusFilter} onChange={e => setStatusFilter(e.target.value)}>
                        <option value="all">All Status</option>
                        <option value="open">Open</option>
                        <option value="closed">Closed</option>
                    </select>
                    <select style={S.select} value={timeFilter} onChange={e => setTimeFilter(e.target.value)}>
                        <option value="all">All Time</option>
                        <option value="hour">Last Hour</option>
                        <option value="day">Last 24h</option>
                        <option value="week">Last 7 Days</option>
                        <option value="month">Last 30 Days</option>
                    </select>
                </div>
            </header>

            {/* ── Stats bar ── */}
            <div style={S.statsBar}>
                {[
                    { label: 'Open', value: totals.open, color: '#fb923c', icon: Clock },
                    { label: 'Resolved', value: totals.closed, color: '#4ade80', icon: CheckCircle },
                    { label: 'Critical', value: totals.critical, color: '#f87171', icon: AlertTriangle },
                    { label: 'Avg Confidence', value: `${totals.avgConf}%`, color: totals.avgConf >= 70 ? '#4ade80' : '#facc15', icon: Shield },
                ].map(({ label, value, color, icon: Icon }) => (
                    <div key={label} style={S.statPill}>
                        <Icon size={13} color={color} />
                        <span style={{ ...S.statVal, color }}>{value}</span>
                        <span style={S.statLbl}>{label}</span>
                    </div>
                ))}
            </div>

            {/* ── Cards grid ── */}
            {loading ? (
                <div style={S.loadingState}>
                    <div style={S.spinner} />
                    <span style={{ color: '#64748b', fontSize: 13 }}>Loading reports…</span>
                </div>
            ) : filtered.length === 0 ? (
                <div style={S.loadingState}>
                    <FileText size={32} color="#334155" />
                    <span style={{ color: '#64748b', fontSize: 13 }}>No incidents match your filters</span>
                </div>
            ) : (
                <div style={S.grid}>
                    {filtered.map(inc => (
                        <div
                            key={inc.id}
                            style={{ ...S.card, ...(selected?.id === inc.id ? S.cardActive : {}) }}
                            onClick={() => setSelected(inc)}
                        >
                            <div style={S.cardTop}>
                                <span style={S.cardId}>#{inc.id?.slice(0, 8)}</span>
                                <StatusChip status={inc.status} />
                            </div>
                            <h3 style={S.cardName}>{inc.alert_name}</h3>
                            <div style={S.cardService}>
                                <Server size={11} color="#475569" />
                                <span style={{ color: '#475569', fontSize: 11 }}>{inc.service}</span>
                            </div>
                            <div style={S.cardFooter}>
                                <div style={S.cardConf}>
                                    <Shield size={11} color="#6366f1" />
                                    <span style={{ fontSize: 11, color: '#64748b' }}>{Math.round((inc.confidence_score || 0) * 100)}% confidence</span>
                                </div>
                                <ChevronRight size={15} color="#334155" />
                            </div>
                        </div>
                    ))}
                </div>
            )}

            {/* ── Detail modal ── */}
            {selected && (
                <div style={S.overlay} onClick={() => setSelected(null)}>
                    <div style={S.modal} onClick={e => e.stopPropagation()}>
                        <button style={S.closeBtn} onClick={() => setSelected(null)}><X size={18} /></button>

                        {/* Modal header */}
                        <div style={S.modalHeader}>
                            <div style={S.modalBadgeRow}>
                                <span style={S.modalBadge}>Incident Analysis</span>
                                <StatusChip status={selected.status} />
                                <SeverityBadge severity={selected.severity} />
                            </div>
                            <h2 style={S.modalTitle}>{selected.alert_name}</h2>
                            <p style={S.modalId}>
                                <Hash size={11} style={{ marginRight: 3 }} />
                                {selected.id}
                            </p>
                        </div>

                        {/* Info grid */}
                        <div style={S.infoGrid}>
                            <div style={S.infoCell}>
                                <span style={S.infoLabel}>Service</span>
                                <span style={S.infoValue}>{selected.service}</span>
                            </div>
                            <div style={S.infoCell}>
                                <span style={S.infoLabel}>Priority</span>
                                <span style={S.infoValue}>{selected.priority || 'P2'}</span>
                            </div>
                            <div style={S.infoCell}>
                                <span style={S.infoLabel}>Detected</span>
                                <span style={S.infoValue}>{new Date(selected.timestamp).toLocaleString()}</span>
                            </div>
                            <div style={S.infoCell}>
                                <span style={S.infoLabel}>AI Confidence</span>
                                <ConfidenceBar score={selected.confidence_score} />
                            </div>
                        </div>

                        {/* RCA findings */}
                        <div style={S.rcaSection}>
                            <div style={S.rcaHeader}>
                                <Activity size={14} color="#6366f1" />
                                <span style={S.rcaSectionTitle}>Root Cause Analysis Findings</span>
                            </div>
                            <div style={S.rcaBody}>
                                <RcaViewer rcaResult={selected.rca_result} />
                            </div>
                        </div>

                        {/* Actions */}
                        <div style={S.modalFooter}>
                            {isAdmin && (
                                <button style={S.actionBtn} onClick={(e) => handleSendAlert(e, selected.id)}>
                                    <Send size={14} /> Send Alert
                                </button>
                            )}
                            <button style={S.downloadBtn} onClick={() => {
                                generatePDF(selected);
                                showNotification('Downloading', 'PDF report generated', 'success');
                            }}>
                                <Download size={14} /> Download PDF Report
                            </button>
                        </div>
                    </div>
                </div>
            )}

            {/* Toast */}
            {notification && (
                <div style={{ ...S.toast, ...(notification.type === 'success' ? S.toastSuccess : S.toastError) }}>
                    {notification.type === 'success' ? <CheckCircle size={14} /> : <AlertCircle size={14} />}
                    <span><strong>{notification.title}:</strong> {notification.message}</span>
                </div>
            )}
        </div>
    );
};

// ─── Styles ────────────────────────────────────────────────────────────────────
const S = {
    root: { display: 'flex', flexDirection: 'column', height: '100%', background: '#080c12', color: '#e2e8f0', fontFamily: "'DM Sans', 'Helvetica Neue', sans-serif", overflow: 'hidden' },
    header: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', padding: '20px 28px', borderBottom: '1px solid rgba(255,255,255,0.05)', flexShrink: 0 },
    headerLeft: { display: 'flex', alignItems: 'center', gap: 14 },
    headerIcon: { width: 40, height: 40, borderRadius: 10, background: 'rgba(99,102,241,0.12)', display: 'flex', alignItems: 'center', justifyContent: 'center' },
    headerTitle: { fontSize: 17, fontWeight: 700, color: '#f1f5f9', margin: 0, letterSpacing: '-0.3px' },
    headerSub: { fontSize: 12, color: '#475569', margin: '2px 0 0' },
    controls: { display: 'flex', gap: 8, alignItems: 'center' },
    searchBox: { display: 'flex', alignItems: 'center', gap: 8, background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(255,255,255,0.07)', borderRadius: 9, padding: '7px 12px' },
    searchInput: { background: 'none', border: 'none', outline: 'none', color: '#e2e8f0', fontSize: 13, width: 180 },
    select: { background: 'rgba(255,255,255,0.04)', border: '1px solid rgba(255,255,255,0.07)', borderRadius: 9, padding: '7px 10px', color: '#94a3b8', fontSize: 12, cursor: 'pointer' },
    // Stats bar
    statsBar: { display: 'flex', gap: 12, padding: '14px 28px', borderBottom: '1px solid rgba(255,255,255,0.05)', flexShrink: 0 },
    statPill: { display: 'flex', alignItems: 'center', gap: 6, padding: '7px 14px', background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(255,255,255,0.06)', borderRadius: 99 },
    statVal: { fontSize: 14, fontWeight: 700 },
    statLbl: { fontSize: 11, color: '#475569' },
    // Grid
    loadingState: { flex: 1, display: 'flex', flexDirection: 'column', alignItems: 'center', justifyContent: 'center', gap: 12 },
    spinner: { width: 24, height: 24, borderRadius: '50%', border: '2px solid rgba(99,102,241,0.2)', borderTopColor: '#6366f1' },
    grid: { flex: 1, overflowY: 'auto', padding: '20px 28px', display: 'grid', gridTemplateColumns: 'repeat(auto-fill, minmax(280px, 1fr))', gap: 14, alignContent: 'start' },
    card: { background: '#0c1118', border: '1px solid rgba(255,255,255,0.06)', borderRadius: 14, padding: '16px', cursor: 'pointer', transition: 'border-color 0.15s, transform 0.15s' },
    cardActive: { borderColor: '#6366f1', background: 'rgba(99,102,241,0.05)' },
    cardTop: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', marginBottom: 10 },
    cardId: { fontSize: 10, color: '#475569', fontFamily: 'monospace' },
    cardName: { fontSize: 14, fontWeight: 600, color: '#e2e8f0', margin: '0 0 6px', lineHeight: 1.35 },
    cardService: { display: 'flex', alignItems: 'center', gap: 5, marginBottom: 12 },
    cardFooter: { display: 'flex', justifyContent: 'space-between', alignItems: 'center', paddingTop: 10, borderTop: '1px solid rgba(255,255,255,0.05)' },
    cardConf: { display: 'flex', alignItems: 'center', gap: 5 },
    badge: { display: 'inline-flex', alignItems: 'center', fontSize: 10, fontWeight: 600, padding: '2px 7px', borderRadius: 99 },
    // Modal
    overlay: { position: 'fixed', inset: 0, background: 'rgba(0,0,0,0.7)', backdropFilter: 'blur(6px)', zIndex: 9000, display: 'flex', alignItems: 'center', justifyContent: 'center', padding: 20 },
    modal: { background: '#0c1118', border: '1px solid rgba(255,255,255,0.08)', borderRadius: 18, width: '100%', maxWidth: 680, maxHeight: '90vh', overflowY: 'auto', position: 'relative', padding: '28px' },
    closeBtn: { position: 'absolute', top: 18, right: 18, background: 'rgba(255,255,255,0.05)', border: 'none', color: '#94a3b8', cursor: 'pointer', borderRadius: 8, padding: 7, display: 'flex' },
    modalHeader: { marginBottom: 20 },
    modalBadgeRow: { display: 'flex', gap: 7, marginBottom: 10, flexWrap: 'wrap' },
    modalBadge: { fontSize: 10, fontWeight: 600, color: '#6366f1', background: 'rgba(99,102,241,0.1)', padding: '2px 8px', borderRadius: 99 },
    modalTitle: { fontSize: 20, fontWeight: 700, color: '#f1f5f9', margin: '0 0 5px', letterSpacing: '-0.3px' },
    modalId: { display: 'flex', alignItems: 'center', fontSize: 11, color: '#475569', fontFamily: 'monospace', margin: 0 },
    infoGrid: { display: 'grid', gridTemplateColumns: '1fr 1fr', gap: 12, marginBottom: 20 },
    infoCell: { background: 'rgba(255,255,255,0.03)', border: '1px solid rgba(255,255,255,0.06)', borderRadius: 10, padding: '12px 14px' },
    infoLabel: { display: 'block', fontSize: 10, color: '#475569', textTransform: 'uppercase', letterSpacing: '0.06em', marginBottom: 6 },
    infoValue: { fontSize: 13, fontWeight: 600, color: '#cbd5e1' },
    confWrap: { display: 'flex', alignItems: 'center', gap: 8 },
    confBar: { flex: 1, height: 5, borderRadius: 99, overflow: 'hidden' },
    confFill: { height: '100%', borderRadius: 99, transition: 'width 0.5s ease' },
    rcaSection: { background: 'rgba(255,255,255,0.02)', border: '1px solid rgba(255,255,255,0.06)', borderRadius: 12, padding: '16px', marginBottom: 20 },
    rcaHeader: { display: 'flex', alignItems: 'center', gap: 7, marginBottom: 12 },
    rcaSectionTitle: { fontSize: 12, fontWeight: 600, color: '#94a3b8' },
    rcaBody: { fontSize: 13, color: '#94a3b8', lineHeight: 1.65, maxHeight: 360, overflowY: 'auto' },
    rcaSubHead: { fontSize: 10, fontWeight: 700, color: '#6366f1', textTransform: 'uppercase', letterSpacing: '0.08em', marginBottom: 8 },
    rcaPill: { display: 'inline-flex', gap: 4, fontSize: 11, background: 'rgba(99,102,241,0.08)', color: '#a5b4fc', padding: '3px 10px', borderRadius: 99, border: '1px solid rgba(99,102,241,0.18)' },
    rcaKvRow: { display: 'flex', gap: 10, paddingBottom: 6, borderBottom: '1px solid rgba(255,255,255,0.04)', marginBottom: 4 },
    rcaKvLabel: { fontSize: 11, fontWeight: 600, color: '#64748b', minWidth: 160, flexShrink: 0 },
    rcaKvValue: { fontSize: 13, color: '#cbd5e1', lineHeight: 1.5 },
    modalFooter: { display: 'flex', gap: 10, justifyContent: 'flex-end' },
    actionBtn: { display: 'flex', alignItems: 'center', gap: 7, background: 'rgba(99,102,241,0.1)', border: '1px solid rgba(99,102,241,0.2)', color: '#818cf8', padding: '9px 16px', borderRadius: 10, fontSize: 13, fontWeight: 600, cursor: 'pointer' },
    downloadBtn: { display: 'flex', alignItems: 'center', gap: 7, background: 'linear-gradient(135deg,#6366f1,#8b5cf6)', border: 'none', color: '#fff', padding: '9px 16px', borderRadius: 10, fontSize: 13, fontWeight: 600, cursor: 'pointer' },
    toast: { position: 'fixed', bottom: 24, right: 24, zIndex: 9999, display: 'flex', alignItems: 'center', gap: 10, padding: '11px 16px', borderRadius: 12, fontSize: 13, fontWeight: 500, boxShadow: '0 8px 32px rgba(0,0,0,0.4)' },
    toastSuccess: { background: '#0f2318', border: '1px solid rgba(74,222,128,0.3)', color: '#4ade80' },
    toastError: { background: '#220d0d', border: '1px solid rgba(248,113,113,0.3)', color: '#f87171' },
};

export default ReportsManager;
