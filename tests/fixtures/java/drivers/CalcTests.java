// Driver for java_runner tests: one PASS, one FAIL, one ERROR, and a data file read.
public class CalcTests
{
	interface Body
	{
		String run() throws Exception;
	}

	public static void main(String[] args)
	{
		check("add_small", () -> String.valueOf(Calc.add(2, 3)), "5");
		check("square_four", () -> String.valueOf(Calc.square(4)), "16");
		check("divide_by_zero", () -> String.valueOf(Calc.divide(1, 0)), "0");
		check("reads_data_file", () -> Calc.firstDataLine(), "id,value");
		System.out.println("this line is not a test result");
	}

	static void check(String name, Body body, String expected)
	{
		try
		{
			String actual = body.run();
			if (actual.equals(expected))
			{
				System.out.println("TEST " + name + " PASS");
			}
			else
			{
				System.out.println("TEST " + name + " FAIL expected=" + expected + " actual=" + actual);
			}
		}
		catch (Exception error)
		{
			System.out.println("TEST " + name + " ERROR " + error.getClass().getSimpleName() + ": " + error.getMessage());
		}
	}
}
