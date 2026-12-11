CREATE TABLE warehouse_rows(
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  row_type VARCHAR(20) NOT NULL,
  storage_price_per_day NUMERIC(10,2) NOT NULL,

  CONSTRAINT chk_warehouse_rows_type
    CHECK(row_type IN ('small', 'large', 'refrigerated')),

  CONSTRAINT chk_warehouse_rows_price
    CHECK(storage_price_per_day >= 0)
);

CREATE TABLE cells(
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  row_id BIGINT NOT NULL,
  cell_number INTEGER NOT NULL,

  CONSTRAINT fk_cells_warehouse_row
    FOREIGN KEY (row_id)
    REFERENCES warehouse_rows(id)
    ON DELETE RESTRICT,

  CONSTRAINT uq_cells_row_number
    UNIQUE(row_id, cell_number),

  CONSTRAINT chk_cells_number
    CHECK(cell_number > 0)
);

CREATE TABLE clients(
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  name VARCHAR(200) NOT NULL,
  
  CONSTRAINT chk_clients_name
        CHECK (LENGTH(TRIM(name)) > 0)
);

CREATE TABLE categories (
    id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,

    name VARCHAR(150) NOT NULL,

    parent_id BIGINT,

    row_type VARCHAR(20),

    CONSTRAINT fk_categories_parent
        FOREIGN KEY (parent_id)
        REFERENCES categories(id)
        ON DELETE RESTRICT,

    CONSTRAINT chk_categories_name
        CHECK (LENGTH(TRIM(name)) > 0),

    CONSTRAINT chk_categories_structure
        CHECK (
            (
                parent_id IS NULL
                AND row_type IS NOT NULL
                AND row_type IN ('small', 'large', 'refrigerated')
            )
            OR
            (
                parent_id IS NOT NULL
                AND row_type IS NULL
            )
        )
);

CREATE UNIQUE INDEX uq_categories_root_row_type
ON categories(row_type)
WHERE parent_id IS NULL;

CREATE TABLE products(
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  client_id BIGINT NOT NULL,
  category_id BIGINT NOT NULL,
  cell_id BIGINT,
  name VARCHAR(200) NOT NULL,
  weight NUMERIC(10,3),
  volume NUMERIC(10,3),
  created_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

  CONSTRAINT fk_products_client
    FOREIGN KEY (client_id)
    REFERENCES clients(id)
    ON DELETE RESTRICT,

  CONSTRAINT fk_products_category
    FOREIGN KEY (category_id)
    REFERENCES categories(id)
    ON DELETE RESTRICT,

  CONSTRAINT fk_products_cell
    FOREIGN KEY (cell_id)
    REFERENCES cells(id)
    ON DELETE RESTRICT,

  CONSTRAINT chk_products_name
    CHECK(LENGTH(TRIM(name)) > 0),

  CONSTRAINT chk_products_weight
    CHECK(weight IS NULL OR weight >= 0),

  CONSTRAINT chk_products_volume
    CHECK(volume IS NULL OR volume >= 0)
);

CREATE UNIQUE INDEX uq_products_cell_id
ON products(cell_id)
WHERE cell_id IS NOT NULL;

CREATE TABLE movements(
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  operation_id UUID NOT NULL,
  product_id BIGINT NOT NULL,
  client_id BIGINT NOT NULL,
  cell_id BIGINT NOT NULL,
  movement_type VARCHAR(20) NOT NULL,
  occurred_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,

  CONSTRAINT fk_movements_product
    FOREIGN KEY (product_id)
    REFERENCES products(id)
    ON DELETE RESTRICT,

  CONSTRAINT fk_movements_client
        FOREIGN KEY (client_id)
        REFERENCES clients(id)
        ON DELETE RESTRICT,

   CONSTRAINT fk_movements_cell
        FOREIGN KEY (cell_id)
        REFERENCES cells(id)
        ON DELETE RESTRICT,

  CONSTRAINT chk_movements_type
        CHECK (movement_type IN ('arrival', 'departure'))
);

CREATE TABLE payments(
  id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
  client_id BIGINT NOT NULL,
  payment_date DATE NOT NULL,
  amount NUMERIC(12, 2) NOT NULL,

  CONSTRAINT fk_payments_client
    FOREIGN KEY (client_id)
    REFERENCES clients(id)
    ON DELETE RESTRICT,

  CONSTRAINT uq_payments_client_date
    UNIQUE(client_id, payment_date),

  CONSTRAINT chk_payments_amount
    CHECK(amount >= 0)
);
