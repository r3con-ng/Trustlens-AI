BEGIN;

CREATE TABLE IF NOT EXISTS public.trustlens_scan_reports (
    scan_id text PRIMARY KEY CHECK (scan_id ~ '^[0-9a-f]{32}$'),
    owner_digest text NOT NULL CHECK (owner_digest ~ '^[0-9a-f]{64}$'),
    created_at timestamptz NOT NULL,
    expires_at timestamptz NOT NULL,
    report jsonb NOT NULL
);

CREATE INDEX IF NOT EXISTS trustlens_owner_reports
    ON public.trustlens_scan_reports (owner_digest, created_at DESC, scan_id);
CREATE INDEX IF NOT EXISTS trustlens_report_expiry ON public.trustlens_scan_reports (expires_at);

CREATE TABLE IF NOT EXISTS public.trustlens_feedback (
    scan_id text PRIMARY KEY REFERENCES public.trustlens_scan_reports (scan_id) ON DELETE CASCADE,
    verdict text NOT NULL CHECK (verdict IN ('helpful', 'too_strong', 'missed_warning')),
    review_status text NOT NULL DEFAULT 'pending' CHECK (review_status IN ('pending', 'reviewed')),
    updated_at timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE public.trustlens_scan_reports ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS trustlens_scan_owner ON public.trustlens_scan_reports;
CREATE POLICY trustlens_scan_owner ON public.trustlens_scan_reports
    USING (owner_digest = current_setting('trustlens.owner', true));

ALTER TABLE public.trustlens_feedback ENABLE ROW LEVEL SECURITY;
DROP POLICY IF EXISTS trustlens_feedback_owner ON public.trustlens_feedback;
CREATE POLICY trustlens_feedback_owner ON public.trustlens_feedback
    USING (EXISTS (
        SELECT 1 FROM public.trustlens_scan_reports AS report
        WHERE report.scan_id = trustlens_feedback.scan_id AND report.expires_at > now()
    ));

CREATE OR REPLACE FUNCTION public.trustlens_purge_expired() RETURNS void
LANGUAGE sql SECURITY DEFINER SET search_path = pg_catalog
AS $$ DELETE FROM public.trustlens_scan_reports WHERE expires_at <= now() $$;
REVOKE ALL ON FUNCTION public.trustlens_purge_expired() FROM PUBLIC;

COMMIT;
