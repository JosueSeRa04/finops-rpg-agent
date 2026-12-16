-- 1. Categorias estrictas para LLM
CREATE TYPE expense_category AS ENUM (
    'fijos',
    'deudas',
    'salud',
    'pareja',
    'ocio',
    'otros'
);

-- 2. Gastos fijos y deudas con fecha de término
CREATE TABLE IF NOT EXISTS fixed_obligations (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) NOT NULL,
    category expense_category NOT NULL,
    amount NUMERIC(10, 2) NOT NULL CHECK (amount > 0),
    frequency VARCHAR(20) NOT NULL CHECK (frequency IN ('weekly', 'biweekly', 'monthly')),
    end_date DATE NULL, -- NULL = indefinido; con fecha = deuda a plazo
    is_active BOOLEAN DEFAULT TRUE,
    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 3. Registro real de gastos e ingresos diarios
CREATE TABLE IF NOT EXISTS transactions (
    id SERIAL PRIMARY KEY,
    description VARCHAR(255) NOT NULL,
    category expense_category NOT NULL,
    amount NUMERIC(10, 2) NOT NULL CHECK (amount > 0),
    is_weekend_budget BOOLEAN DEFAULT FALSE, -- TRUE si descuenta del tope de fin de semana
    ocurred_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 4. Registro de XP semanal (Sistema RPG)
CREATE TABLE IF NOT EXISTS xp_logs(
    id SERIAL PRIMARY KEY,
    mission_code VARCHAR(50) NOT NULL, -- ej: 'tech_block', 'sunday_gold', 'friday_sleep', 'weekend_budget'.
    xp_earned INT NOT NULL CHECK (xp_earned > 0),
    notes VARCHAR(255),
    logged_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
);

-- 5. Configuracion de presupuestos y metas
CREATE TABLE IF NOT EXISTS budgets (
    id SERIAL PRIMARY KEY,
    name VARCHAR(100) UNIQUE NOT NULL,
    amount NUMERIC(10, 2) NOT NULL,
    period VARCHAR(20) NOT NULL CHECK (period IN ('weekly', 'biweekly', 'monthly'))
);

-- ============================================
-- DATOS SEMILLA
-- ============================================
INSERT INTO fixed_obligations (name, category, amount, frequency, end_date) VALUES
('Apoyo familiar', 'fijos', 1000.00, 'weekly', NULL),
('Gasolina moto', 'fijos', 289.00, 'weekly', NULL),
('Internet casa', 'fijos', 419.00, 'monthly', NULL),
('Plan Telcel', 'fijos', 349.00, 'monthly', NULL),
('Psicóloga', 'salud', 250.00, 'weekly', NULL),
('Mensualidad colchón y celular', 'deudas', 990.00, 'monthly', '2027-08-31'),
('Pago a hermana', 'deudas', 500.00, 'monthly', '2027-08-31');

INSERT INTO budgets (name, amount, period) VALUES
('ingreso_quincenal', 12400.00, 'biweekly'),
('tope_fin_de_semana', 1000.00, 'weekly'),
('meta_ahorro_mensual', 8000.00, 'monthly')
ON CONFLICT (name) DO NOTHING;

-- Tu primer registro de XP real (Día 1 completado)
INSERT INTO xp_logs (mission_code, xp_earned, notes) VALUES
('tech_block', 10, 'Día 1: Docker + FastAPI + Postgres healthcheck listo');