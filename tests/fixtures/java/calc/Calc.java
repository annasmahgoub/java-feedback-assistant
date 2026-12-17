import java.io.BufferedReader;
import java.io.FileReader;
import java.io.IOException;

// A tiny "submission" for java_runner tests. square() is wrong on purpose.
public class Calc
{
	static int add(int a, int b)
	{
		return a + b;
	}

	static int square(int x)
	{
		return x * 3;
	}

	static int divide(int a, int b)
	{
		return a / b;
	}

	static void spin()
	{
		while (true)
		{
		}
	}

	static String firstDataLine() throws IOException
	{
		try (BufferedReader reader = new BufferedReader(new FileReader("data.csv")))
		{
			return reader.readLine();
		}
	}
}
