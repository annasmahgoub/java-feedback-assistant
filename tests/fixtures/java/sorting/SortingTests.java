import java.util.ArrayList;
import java.util.List;

// Hand-written driver for java_runner tests on the Sorting Lab. It is a test fixture,
// not an instructor test suite. Each sort runs on a few lists; a test passes when the
// list holds the same People objects, sorted by id.
public class SortingTests
{
	static final String[] SORTS = {"merge", "bubble", "selection", "insertion"};
	static final String[] INPUT_NAMES = {"file_order", "empty", "single", "two"};
	static final int[][] INPUTS = {
		{207, 203, 210, 205, 201, 208, 202, 209, 206, 204},
		{},
		{5},
		{2, 1},
	};

	public static void main(String[] args)
	{
		for (String sort : SORTS)
		{
			for (int i = 0; i < INPUTS.length; i++)
			{
				runCase(sort + "_" + INPUT_NAMES[i], sort, INPUTS[i]);
			}
		}
	}

	static void runCase(String name, String sort, int[] ids)
	{
		try
		{
			ArrayList<People> people = new ArrayList<>();
			for (int id : ids)
			{
				people.add(new People(id, "Person " + id, 20, "City", "ST"));
			}
			ArrayList<People> expected = new ArrayList<>(people);
			expected.sort((a, b) -> Integer.compare(a.getId(), b.getId()));

			callSort(sort, people);

			// People has no equals(), so this compares the same objects in the same order.
			if (people.equals(expected))
			{
				System.out.println("TEST " + name + " PASS");
			}
			else
			{
				System.out.println("TEST " + name + " FAIL expected=" + idsOf(expected) + " actual=" + idsOf(people));
			}
		}
		catch (Throwable error) // Throwable, so StackOverflowError is reported too
		{
			System.out.println("TEST " + name + " ERROR " + error.getClass().getSimpleName() + ": " + error.getMessage());
		}
	}

	static void callSort(String sort, ArrayList<People> people)
	{
		switch (sort)
		{
			case "merge": Main.mergeSort(people); break;
			case "bubble": Main.bubbleSort(people); break;
			case "selection": Main.selectionSort(people); break;
			default: Main.insertionSort(people); break;
		}
	}

	static String idsOf(List<People> people)
	{
		List<Integer> ids = new ArrayList<>();
		for (People person : people)
		{
			ids.add(person.getId());
		}
		return ids.toString().replace(" ", "");
	}
}
