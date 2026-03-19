-- Performance indexes for fan database
-- Run this against the RDS PostgreSQL database

-- Ticket table indexes (3.6M rows)
-- Common queries: by fan_id, event_date, product filters
CREATE INDEX IF NOT EXISTS idx_ticket_fan_id ON ticket(fan_id);
CREATE INDEX IF NOT EXISTS idx_ticket_event_date ON ticket(event_date);
CREATE INDEX IF NOT EXISTS idx_ticket_created_at ON ticket(created_at);
CREATE INDEX IF NOT EXISTS idx_ticket_product_id ON ticket(product_id);

-- Communication table indexes (11.6M rows)
-- Common queries: by fan_id, sent_at, channel, source
CREATE INDEX IF NOT EXISTS idx_communication_fan_id ON communication(fan_id);
CREATE INDEX IF NOT EXISTS idx_communication_sent_at ON communication(sent_at);
CREATE INDEX IF NOT EXISTS idx_communication_channel ON communication(channel);
CREATE INDEX IF NOT EXISTS idx_communication_source ON communication(source);

-- Fan table indexes (472K rows)
-- Common queries: by email, created_at
CREATE INDEX IF NOT EXISTS idx_fan_email ON fan(email);
CREATE INDEX IF NOT EXISTS idx_fan_created_at ON fan(created_at);

-- Fan attribute table indexes (14M rows)
-- Common queries: by fan_id, attribute_name
CREATE INDEX IF NOT EXISTS idx_fan_attribute_fan_id ON fan_attribute(fan_id);
CREATE INDEX IF NOT EXISTS idx_fan_attribute_name ON fan_attribute(attribute_name);

-- Fan permission table indexes (2.4M rows)
CREATE INDEX IF NOT EXISTS idx_fan_permission_fan_id ON fan_permission(fan_id);

-- Membership table indexes (128K rows)
CREATE INDEX IF NOT EXISTS idx_membership_fan_id ON membership(fan_id);
CREATE INDEX IF NOT EXISTS idx_membership_season ON membership(season);

-- Merchandise table indexes (871K rows)
CREATE INDEX IF NOT EXISTS idx_merchandise_fan_id ON merchandise(fan_id);

-- Analyze tables to update statistics after creating indexes
ANALYZE ticket;
ANALYZE communication;
ANALYZE fan;
ANALYZE fan_attribute;
ANALYZE fan_permission;
ANALYZE membership;
ANALYZE merchandise;
