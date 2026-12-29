CREATE TABLE orders (
  id       BIGINT PRIMARY KEY,
  customer TEXT NOT NULL,
  status   TEXT NOT NULL,
  amount   DOUBLE PRECISION NOT NULL
);

-- Without this, an update can replace a long text value in Spice with a placeholder.
ALTER TABLE orders REPLICA IDENTITY FULL;

INSERT INTO orders (id, customer, status, amount) VALUES
  (1, 'Ada',   'shipped', 120.5),
  (2, 'Grace', 'shipped', 80),
  (3, 'Alan',  'pending', 42.25),
  (4, 'Edsger', 'pending', 310);
