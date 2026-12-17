// Driver for java_runner tests: an exception escapes after the first test.
public class CrashTests
{
	public static void main(String[] args)
	{
		System.out.println("TEST add_small PASS");
		throw new IllegalStateException("driver crashed");
	}
}
