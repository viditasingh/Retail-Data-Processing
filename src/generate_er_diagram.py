"""
generate_er_diagram.py - ER Diagram Generator for RetailPulse

This script generates an Entity-Relationship diagram showing all database tables
and their relationships using matplotlib.

Output:
- diagrams/er_diagram.png

Usage:
    python src/generate_er_diagram.py
"""

import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
from matplotlib.patches import FancyBboxPatch, FancyArrowPatch
import os

# Output path
OUTPUT_PATH = os.path.join(os.path.dirname(__file__), "../diagrams")


def draw_table(ax, x, y, table_name, columns, pk_columns=None, fk_columns=None, width=2.2, row_height=0.25):
    """
    Draw a table entity on the diagram.

    Args:
        ax: Matplotlib axes
        x, y: Position (top-left corner)
        table_name: Name of the table
        columns: List of column names
        pk_columns: List of primary key column names
        fk_columns: Dict of FK column name -> referenced table
        width: Width of the table box
        row_height: Height of each row
    """
    if pk_columns is None:
        pk_columns = []
    if fk_columns is None:
        fk_columns = {}

    total_height = (len(columns) + 1) * row_height

    # Draw table header
    header = FancyBboxPatch((x, y - row_height), width, row_height,
                            boxstyle="round,pad=0.02,rounding_size=0.1",
                            facecolor='#2E75B6', edgecolor='#1a4a7a', linewidth=2)
    ax.add_patch(header)
    ax.text(x + width/2, y - row_height/2, table_name,
            ha='center', va='center', fontsize=9, fontweight='bold', color='white')

    # Draw columns
    for i, col in enumerate(columns):
        col_y = y - (i + 2) * row_height

        # Determine background color
        if col in pk_columns:
            bg_color = '#FFF2CC'  # Light yellow for PK
        elif col in fk_columns:
            bg_color = '#E2EFDA'  # Light green for FK
        else:
            bg_color = '#FFFFFF'  # White for regular columns

        # Draw column box
        col_box = FancyBboxPatch((x, col_y), width, row_height,
                                 boxstyle="square,pad=0",
                                 facecolor=bg_color, edgecolor='#CCCCCC', linewidth=1)
        ax.add_patch(col_box)

        # Column text with markers
        prefix = ""
        if col in pk_columns:
            prefix = "PK "
        if col in fk_columns:
            prefix += "FK "

        ax.text(x + 0.1, col_y + row_height/2, f"{prefix}{col}",
                ha='left', va='center', fontsize=7,
                fontweight='bold' if col in pk_columns else 'normal')

    # Draw border around entire table
    border = FancyBboxPatch((x, y - total_height), width, total_height,
                            boxstyle="round,pad=0.02,rounding_size=0.1",
                            facecolor='none', edgecolor='#1a4a7a', linewidth=2)
    ax.add_patch(border)

    return y - total_height


def draw_relationship(ax, start_xy, end_xy, label="", color='#666666'):
    """
    Draw a relationship line between two tables.

    Args:
        ax: Matplotlib axes
        start_xy: Starting point (x, y)
        end_xy: Ending point (x, y)
        label: Relationship label
        color: Line color
    """
    ax.annotate('', xy=end_xy, xytext=start_xy,
                arrowprops=dict(arrowstyle='->', color=color, lw=1.5,
                               connectionstyle="arc3,rad=0.1"))


def main():
    """Generate the ER diagram."""
    print("=" * 60)
    print("RetailPulse - ER Diagram Generator")
    print("=" * 60)

    # Ensure output directory exists
    os.makedirs(OUTPUT_PATH, exist_ok=True)

    # Create figure
    fig, ax = plt.subplots(figsize=(18, 14))
    ax.set_xlim(-1, 17)
    ax.set_ylim(-12, 1)
    ax.set_aspect('equal')
    ax.axis('off')

    # Title
    ax.text(8, 0.5, 'RetailPulse - Entity Relationship Diagram',
            ha='center', va='center', fontsize=16, fontweight='bold')

    # Define table schemas
    tables = {
        'stores': {
            'columns': ['store_id', 'store_name', 'store_city', 'store_region', 'opening_date'],
            'pk': ['store_id'],
            'fk': {},
            'pos': (0, 0)
        },
        'products': {
            'columns': ['product_id', 'product_name', 'product_category', 'unit_price',
                       'current_stock_level', 'restock_flag'],
            'pk': ['product_id'],
            'fk': {},
            'pos': (6, 0)
        },
        'promotion_details': {
            'columns': ['promotion_id', 'promotion_name', 'start_date', 'end_date',
                       'discount_percentage', 'applicable_category'],
            'pk': ['promotion_id'],
            'fk': {},
            'pos': (12, 0)
        },
        'customer_details': {
            'columns': ['customer_id', 'first_name', 'email', 'loyalty_status',
                       'total_loyalty_points', 'last_purchase_date', 'segment_id',
                       'customer_phone', 'customer_since', 'promotion_sensitivity'],
            'pk': ['customer_id'],
            'fk': {},
            'pos': (0, -4)
        },
        'store_sales_header': {
            'columns': ['transaction_id', 'customer_id', 'store_id',
                       'transaction_date', 'total_amount'],
            'pk': ['transaction_id'],
            'fk': {'customer_id': 'customer_details', 'store_id': 'stores'},
            'pos': (6, -4.5)
        },
        'store_sales_line_items': {
            'columns': ['line_item_id', 'transaction_id', 'product_id',
                       'promotion_id', 'quantity', 'line_item_amount'],
            'pk': ['line_item_id'],
            'fk': {'transaction_id': 'store_sales_header', 'product_id': 'products',
                   'promotion_id': 'promotion_details'},
            'pos': (12, -4.5)
        },
        'loyalty_rules': {
            'columns': ['rule_id', 'rule_name', 'points_per_unit_spend',
                       'min_spend_threshold', 'bonus_points', 'start_date', 'end_date'],
            'pk': ['rule_id'],
            'fk': {},
            'pos': (0, -8)
        },
        'rfm_summary': {
            'columns': ['customer_id', 'recency_days', 'frequency',
                       'monetary_value', 'calculated_at'],
            'pk': ['customer_id'],
            'fk': {'customer_id': 'customer_details'},
            'pos': (6, -8.5)
        },
        'customer_predictions': {
            'columns': ['customer_id', 'predicted_next_spend',
                       'months_used', 'predicted_at'],
            'pk': ['customer_id'],
            'fk': {'customer_id': 'customer_details'},
            'pos': (12, -8.5)
        }
    }

    # Draw all tables
    table_positions = {}
    for table_name, info in tables.items():
        x, y = info['pos']
        bottom = draw_table(ax, x, y, table_name, info['columns'],
                           info['pk'], info['fk'], width=2.8)
        table_positions[table_name] = {'x': x, 'y': y, 'bottom': bottom, 'width': 2.8}

    # Draw relationships
    relationships = [
        ('store_sales_header', 'stores', 'store_id'),
        ('store_sales_header', 'customer_details', 'customer_id'),
        ('store_sales_line_items', 'store_sales_header', 'transaction_id'),
        ('store_sales_line_items', 'products', 'product_id'),
        ('store_sales_line_items', 'promotion_details', 'promotion_id'),
        ('rfm_summary', 'customer_details', 'customer_id'),
        ('customer_predictions', 'customer_details', 'customer_id'),
    ]

    # Draw relationship lines with proper connections
    for child, parent, via in relationships:
        child_pos = table_positions[child]
        parent_pos = table_positions[parent]

        # Calculate connection points
        child_x = child_pos['x']
        child_y = (child_pos['y'] + child_pos['bottom']) / 2
        parent_x = parent_pos['x'] + parent_pos['width']
        parent_y = (parent_pos['y'] + parent_pos['bottom']) / 2

        # Adjust for different positions
        if child_pos['x'] < parent_pos['x']:
            child_x = child_pos['x'] + child_pos['width']
            parent_x = parent_pos['x']
        elif child_pos['x'] > parent_pos['x']:
            child_x = child_pos['x']
            parent_x = parent_pos['x'] + parent_pos['width']
        else:
            # Same column - connect top/bottom
            if child_pos['y'] < parent_pos['y']:
                child_x = child_pos['x'] + child_pos['width'] / 2
                parent_x = parent_pos['x'] + parent_pos['width'] / 2
                child_y = child_pos['y']
                parent_y = parent_pos['bottom']
            else:
                child_x = child_pos['x'] + child_pos['width'] / 2
                parent_x = parent_pos['x'] + parent_pos['width'] / 2
                child_y = child_pos['bottom']
                parent_y = parent_pos['y']

        ax.annotate('', xy=(parent_x, parent_y), xytext=(child_x, child_y),
                    arrowprops=dict(arrowstyle='-|>', color='#666666', lw=1.2,
                                   connectionstyle="arc3,rad=0.2", shrinkA=5, shrinkB=5))

    # Add legend
    legend_y = -11
    legend_elements = [
        (mpatches.Patch(facecolor='#FFF2CC', edgecolor='#CCCCCC'), 'Primary Key (PK)'),
        (mpatches.Patch(facecolor='#E2EFDA', edgecolor='#CCCCCC'), 'Foreign Key (FK)'),
        (mpatches.Patch(facecolor='#2E75B6', edgecolor='#1a4a7a'), 'Table Header'),
    ]

    ax.legend([e[0] for e in legend_elements], [e[1] for e in legend_elements],
              loc='lower center', ncol=3, fontsize=9, framealpha=0.9)

    # Save the diagram
    output_file = os.path.join(OUTPUT_PATH, "er_diagram.png")
    plt.tight_layout()
    plt.savefig(output_file, dpi=150, bbox_inches='tight', facecolor='white')
    plt.close()

    print(f"ER diagram saved to: {output_file}")
    print("=" * 60)


if __name__ == "__main__":
    main()
