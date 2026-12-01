BEGIN;

-- A single, replaceable URLhaus snapshot shared by warm function instances.
-- Values are sorted 16-byte keyed digests, not the provider's raw URLs.
CREATE TABLE IF NOT EXISTS public.trustlens_feed_snapshots (
    source text PRIMARY KEY CHECK (source IN ('urlhaus')),
    updated_at timestamptz NOT NULL,
    digests bytea NOT NULL,
    url_count integer NOT NULL CHECK (url_count > 0),
    refreshed_at timestamptz NOT NULL DEFAULT now(),
    CHECK (octet_length(digests) = url_count * 16)
);

COMMIT;
