SELECT p.category, SUM(o.item['quantity'] * p.price) AS revenue
FROM (SELECT id, UNNEST(items) AS item FROM orders) o
JOIN products p ON p.id = o.item['product_id']
GROUP BY p.category
ORDER BY revenue DESC;
