# =====================================================
#  MULTI-TOOL MATH AGENT MCP SERVER (MCP STYLE)
# =====================================================

from mcp.server.fastmcp import FastMCP

from mcp.types import TextContent
import sympy as sp
import numpy as np
import matplotlib.pyplot as plt
import io
import base64
import sys



mcp = FastMCP("Maths Automation")

# =====================================================
#  MATH TOOLS
# =====================================================

@mcp.tool()
def calculate(expression: str) -> dict:
    """
    Evaluates a numeric or arithmetic expression.

    Args:
        expression: The math expression (e.g., "2 + 3 * 5" or "sin(pi/4)")

    Returns:
        dict: Response with evaluation result or error message
    """
    try:
        safe_globals = {"np": np, "sin": np.sin, "cos": np.cos, "sqrt": np.sqrt, "pi": np.pi, "exp": np.exp}
        result = eval(expression.replace("^", "**"), {"__builtins__": {}}, safe_globals)
        return {
            "content": [TextContent(type="text", text=f"Result: {result}")]
        }
    except Exception as e:
        return {
            "content": [TextContent(type="text", text=f"Error evaluating expression: {e}")]
        }


@mcp.tool()
def differentiate(expression: str, variable: str = "x") -> dict:
    """
    Computes the symbolic derivative of an expression.

    Args:
        expression: The function to differentiate (e.g., "x^3 + 2x")
        variable: Variable with respect to which to differentiate (default: "x")

    Returns:
        dict: Response with derivative or error
    """
    try:
        x = sp.Symbol(variable)
        expr = sp.sympify(expression)
        derivative = sp.diff(expr, x)
        return {
            "content": [TextContent(type="text", text=f"d({expression})/d{variable} = {derivative}")]
        }
    except Exception as e:
        return {
            "content": [TextContent(type="text", text=f"Error differentiating expression: {e}")]
        }


@mcp.tool()
def integrate(expression: str, variable: str = "x") -> dict:
    """
    Computes the symbolic integral of an expression.

    Args:
        expression: Expression to integrate (e.g., "x^2")
        variable: Variable of integration (default: "x")

    Returns:
        dict: Response with integral result or error
    """
    try:
        x = sp.Symbol(variable)
        expr = sp.sympify(expression)
        integral = sp.integrate(expr, x)
        return {
            "content": [TextContent(type="text", text=f"∫({expression}) d{variable} = {integral} + C")]
        }
    except Exception as e:
        return {
            "content": [TextContent(type="text", text=f"Error integrating expression: {e}")]
        }


@mcp.tool()
def solve_equation(equation: str, variable: str = "x") -> dict:
    """
    Solves algebraic equations symbolically.

    Args:
        equation: Equation as a string (e.g., "x^2 - 5x + 6 = 0")
        variable: Variable to solve for (default: "x")

    Returns:
        dict: Response with solution(s) or error
    """
    try:
        x = sp.Symbol(variable)
        lhs, rhs = equation.split("=")
        sol = sp.solve(sp.Eq(sp.sympify(lhs), sp.sympify(rhs)), x)
        return {
            "content": [TextContent(type="text", text=f"Solutions for {variable}: {sol}")]
        }
    except Exception as e:
        return {
            "content": [TextContent(type="text", text=f"Error solving equation: {e}")]
        }


@mcp.tool()
def compute_stats(numbers: str) -> dict:
    """
    Computes mean and standard deviation from a comma-separated list of numbers.

    Args:
        numbers: e.g., "2, 4, 4, 4, 5, 5, 7, 9"

    Returns:
        dict: Response with mean and standard deviation
    """
    try:
        nums = np.array([float(x.strip()) for x in numbers.split(",")])
        mean = np.mean(nums)
        std = np.std(nums)
        return {
            "content": [TextContent(type="text", text=f"Mean = {mean}, Std Dev = {std}")]
        }
    except Exception as e:
        return {
            "content": [TextContent(type="text", text=f"Error computing stats: {e}")]
        }


@mcp.tool()
def plot_function(expression: str, variable: str = "x", start: float = -10, end: float = 10) -> dict:
    """
    Plots a mathematical function y = f(x) and returns the base64 image.

    Args:
        expression: Function to plot (e.g., "sin(x)")
        variable: Variable name (default: "x")
        start: Start of range
        end: End of range

    Returns:
        dict: Response with base64-encoded PNG image
    """
    try:
        x = np.linspace(float(start), float(end), 400)
        y = eval(expression.replace("^", "**"),
                 {"np": np, variable: x, "sin": np.sin, "cos": np.cos, "exp": np.exp, "sqrt": np.sqrt})
        plt.figure()
        plt.plot(x, y)
        plt.title(f"y = {expression}")
        plt.xlabel(variable)
        plt.ylabel("y")
        plt.grid(True)

        buf = io.BytesIO()
        plt.savefig(buf, format="png")
        plt.close()
        buf.seek(0)
        img_b64 = base64.b64encode(buf.read()).decode("utf-8")

        return {
            "content": [TextContent(type="text", text=f"Plot (base64 PNG): {img_b64[:100]}... [truncated]")]
        }
    except Exception as e:
        return {
            "content": [TextContent(type="text", text=f"Error plotting function: {e}")]
        }


# =====================================================
#  SERVER ENTRYPOINT
# =====================================================

if __name__ == "__main__":
    # Check if running with mcp dev command
    print("STARTING")
    if len(sys.argv) > 1 and sys.argv[1] == "dev":
        mcp.run()  # Run without transport for dev server
    else:
        mcp.run(transport="stdio")  # Run with stdio for direct execution
