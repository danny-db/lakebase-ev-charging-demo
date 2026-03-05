-- ============================================================
-- Charge Up Australia - Seed Data
-- ============================================================
-- Sample user reports and station statuses for demo purposes.
-- Run after setup.sql.
-- ============================================================

-- Sample user reports (realistic scenarios)
INSERT INTO charging.user_reports (station_id, reporter_name, report_type, description, severity, created_at)
VALUES
  -- Sydney area reports
  (1, 'Sarah M.', 'broken', 'Screen is cracked, unable to start charging session. Connector appears physically damaged.', 5, NOW() - INTERVAL '2 hours'),
  (1, 'James K.', 'broken', 'Confirming previous report - charger #2 at this station is out of order.', 4, NOW() - INTERVAL '1 hour'),
  (2, 'Priya R.', 'billing_issue', 'Was charged $45 for a 20-minute session. Rate shown on app was $0.40/kWh but billed at $0.85/kWh.', 3, NOW() - INTERVAL '6 hours'),
  (3, 'Tom W.', 'offline', 'Both chargers showing offline on the station display. No error code visible.', 4, NOW() - INTERVAL '30 minutes'),

  -- Melbourne area reports
  (10, 'Li Chen', 'wrong_info', 'App says this location has 4 DC fast chargers, but there are only 2. The other 2 are AC Type 2.', 2, NOW() - INTERVAL '1 day'),
  (11, 'Emma B.', 'other', 'Great charger but no lighting at night. Felt unsafe charging after dark.', 2, NOW() - INTERVAL '3 days'),
  (12, 'Raj P.', 'broken', 'CCS2 connector cable is frayed near the plug. Might be a safety hazard.', 5, NOW() - INTERVAL '4 hours'),

  -- Brisbane area reports
  (20, 'Dave S.', 'offline', 'Station has been offline for 3 days now. Is anyone coming to fix this?', 4, NOW() - INTERVAL '3 days'),
  (21, 'Maria G.', 'billing_issue', 'Charged for 45 minutes but the session ended after 20. No refund option in the app.', 3, NOW() - INTERVAL '12 hours'),

  -- Regional reports
  (30, 'Chris H.', 'other', 'Only charger for 100km on the highway. If this goes down, EVs are stranded. Please add redundancy.', 3, NOW() - INTERVAL '5 days'),
  (31, 'Anh T.', 'broken', 'Error code E-4502 on screen. Wont initiate charging. Tried both connectors.', 4, NOW() - INTERVAL '8 hours');

-- Sample station statuses
INSERT INTO charging.station_status (station_id, status, last_updated, updated_by)
VALUES
  (1, 'maintenance', NOW() - INTERVAL '1 hour', 'ops_team'),
  (2, 'available', NOW() - INTERVAL '10 minutes', 'system'),
  (3, 'offline', NOW() - INTERVAL '30 minutes', 'auto_monitor'),
  (10, 'available', NOW() - INTERVAL '5 minutes', 'system'),
  (11, 'in_use', NOW() - INTERVAL '2 minutes', 'system'),
  (12, 'maintenance', NOW() - INTERVAL '3 hours', 'ops_team'),
  (20, 'offline', NOW() - INTERVAL '3 days', 'auto_monitor'),
  (21, 'available', NOW() - INTERVAL '1 minute', 'system'),
  (30, 'available', NOW() - INTERVAL '15 minutes', 'system'),
  (31, 'offline', NOW() - INTERVAL '8 hours', 'auto_monitor')
ON CONFLICT (station_id) DO UPDATE SET
  status = EXCLUDED.status,
  last_updated = EXCLUDED.last_updated,
  updated_by = EXCLUDED.updated_by;
