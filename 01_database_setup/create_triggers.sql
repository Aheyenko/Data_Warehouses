CREATE OR REPLACE FUNCTION check_cells_limit()
RETURNS TRIGGER AS $$
DECLARE
    current_cells_count INTEGER;
BEGIN
    PERFORM id
    FROM warehouse_rows
    WHERE id = NEW.row_id
    FOR UPDATE;
    IF NOT FOUND THEN
        RAISE EXCEPTION 'Ряд з ID % не існує.', NEW.row_id;
    END IF;
    IF TG_OP = 'UPDATE' THEN
        SELECT COUNT(*)
        INTO current_cells_count
        FROM cells
        WHERE row_id = NEW.row_id
          AND id <> OLD.id;
    ELSE
        SELECT COUNT(*)
        INTO current_cells_count
        FROM cells
        WHERE row_id = NEW.row_id;
    END IF;
    IF current_cells_count >= 100 THEN
        RAISE EXCEPTION
            'Ряд з ID % вже має максимально допустимі 100 комірок.',
            NEW.row_id;
    END IF;

    RETURN NEW;
END;
$$ LANGUAGE plpgsql;

CREATE TRIGGER trg_check_cells_limit
BEFORE INSERT OR UPDATE OF row_id
ON cells
FOR EACH ROW
EXECUTE FUNCTION check_cells_limit();
