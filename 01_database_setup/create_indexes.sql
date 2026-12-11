CREATE INDEX idx_cells_row_id
    ON cells(row_id);

CREATE INDEX idx_categories_parent_id
    ON categories(parent_id);

CREATE INDEX idx_products_client_id
    ON products(client_id);

CREATE INDEX idx_products_category_id
    ON products(category_id);

CREATE INDEX idx_movements_product_id
    ON movements(product_id);

CREATE INDEX idx_movements_client_id
    ON movements(client_id);

CREATE INDEX idx_movements_operation_id
    ON movements(operation_id);

CREATE INDEX idx_movements_occurred_at
    ON movements(occurred_at);

CREATE INDEX idx_payments_client_id
    ON payments(client_id);

CREATE UNIQUE INDEX uq_clients_name
ON clients (LOWER(TRIM(name)));

CREATE UNIQUE INDEX uq_categories_root_name
ON categories (LOWER(TRIM(name)))
WHERE parent_id IS NULL;

CREATE UNIQUE INDEX uq_categories_child_name
ON categories (parent_id, LOWER(TRIM(name)))
WHERE parent_id IS NOT NULL;
