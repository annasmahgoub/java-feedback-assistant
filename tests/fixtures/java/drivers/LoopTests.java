// Driver for java_runner tests: the second test never finishes.
public class LoopTests
{
	public static void main(String[] args)
	{
		System.out.println("TEST add_small " + (Calc.add(2, 3) == 5 ? "PASS" : "FAIL expected=5"));
		Calc.spin();
		System.out.println("TEST after_loop PASS");
	}
}
