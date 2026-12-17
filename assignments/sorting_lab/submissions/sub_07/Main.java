import java.io.BufferedReader;
import java.io.FileReader;
import java.io.IOException;
import java.util.ArrayList;
import java.util.Scanner;

public class Main
{
	public static ArrayList<People> people = new ArrayList<>();
	public static String peopleFile = "people.csv";

	public static void main(String[] args)
	{
		Scanner scanner = new Scanner(System.in);
		boolean running = true;

		while (running)
		{
			printMenu();

			String choice = scanner.nextLine().trim();

			switch (choice)
			{
				case "1":
					readData();
					break;
				case "2":
					displayData();
					break;
				case "3":
					if (hasData())
					{
						mergeSort(people);
						System.out.println("\nMerge Sort finished. People are now in ID order.");
					}
					break;
				case "4":
					if (hasData())
					{
						bubbleSort(people);
						System.out.println("\nBubble Sort finished. People are now in ID order.");
					}
					break;
				case "5":
					if (hasData())
					{
						selectionSort(people);
						System.out.println("\nSelection Sort finished. People are now in ID order.");
					}
					break;
				case "6":
					if (hasData())
					{
						insertionSort(people);
						System.out.println("\nInsertion Sort finished. People are now in ID order.");
					}
					break;
				case "7":
					System.out.println("\nGoodbye, and thanks for using People Sorter.");
					running = false;
					break;
					
				default:
					System.out.println("\nThat is not a menu option. Enter a number from 1 to 7.");
			}
		}
		scanner.close();
	}

//----------------------
	public static void printMenu()
	{
		System.out.println();
		System.out.println("=== PEOPLE SORTER ===");
		System.out.println("1. Read Data");
		System.out.println("2. Display Data");
		System.out.println("3. Merge Sort");
		System.out.println("4. Bubble Sort");
		System.out.println("5. Selection Sort");
		System.out.println("6. Insertion Sort");
		System.out.println("7. Exit");
		System.out.print("Pick an option (1-7): ");
	}

//----------------------
	public static void readData()
	{
		ArrayList<People> loaded = new ArrayList<>();

		try (BufferedReader peopleFH = new BufferedReader(new FileReader(peopleFile)))
		{
			String line = peopleFH.readLine();

			line = peopleFH.readLine();

			while (line != null)
			{
				if (line.trim().length() > 0)
				{
					String[] data = line.split(",");

					int id = Integer.parseInt(data[0].trim());
					String name = data[1].trim();
					int age = Integer.parseInt(data[2].trim());
					String city = data[3].trim();
					String state = data[4].trim();

					loaded.add(new People(id, name, age, city, state));
				}

				line = peopleFH.readLine();
			}
		}
		catch (IOException e)
		{
			System.out.println("\nError: could not open " + peopleFile
							+ " - make sure it is in the project folder.");
			return;
		}

		//replace the old records instead of adding on to them
		people.clear();
		people.addAll(loaded);

		System.out.println("\nRead " + people.size() 
							+ " people from " + peopleFile + ".");
	}

//-------------------
	public static void displayData()
	{
		if (!hasData())
		{
			return;
		}

		System.out.println("Showing " + people.size() + " people:");

		for (int i = 0; i < people.size(); i++)
		{
			System.out.println("#" + people.get(i).getId() + " " + people.get(i).getName() + ", age " + people.get(i).getAge() + ", " + people.get(i).getCity());
		}
	}

	public static boolean hasData()
	{
		if (people.isEmpty())
		{
			System.out.println("There is no data yet. Choose 1 to read the file first.");
			return false;
		}
		return true;
	}

//---------------------
//	MERGE SORT	//
	static ArrayList<People> merge(ArrayList<People> left, ArrayList<People> right)
	{
		ArrayList<People> result = new ArrayList<>();
		int l = 0; 
		int r = 0; 

		while (l < left.size() && r < right.size())
		{
			if (left.get(l).getId() <= right.get(r).getId())
			{
				result.add(left.get(l));
				l++;
			}
			else
			{
				result.add(right.get(r));
				r++;
			}
		}

		while (l < left.size())
		{
			result.add(left.get(l));
			l++;
		}

		while (r < right.size())
		{
			result.add(right.get(r));
			r++;
		}

		return result;
	}

	static void mergeSort(ArrayList<People> people)
	{
		int n = people.size();
		if (n <= 1)
		{
			return;
		}
	
		int mid = n / 2;

		ArrayList<People> left = new ArrayList<>();
		ArrayList<People> right = new ArrayList<>();

		for (int i = 0; i < mid; i++)
		{
			left.add(people.get(i));
		}
		for (int i = mid; i < n; i++)
		{
			right.add(people.get(i));
		}
	
		mergeSort(left);
		mergeSort(right);

		ArrayList<People> merged = merge(left, right);
		for (int i = 0; i < n; i++)
		{
			people.set(i, merged.get(i));
		}
	}

//	BUBBLE SORT	//
	static void bubbleSort(ArrayList<People> people)
	{
		int n = people.size();

		for (int i = 0; i < n - 1; i++) 			
		{
			for (int j = 0; j < n - 1 - i; j++)		
			{
				if (people.get(j).getId() > people.get(j + 1).getId())
				{
					People temp = people.get(j);
					people.set(j, people.get(j + 1)); 		
					people.set(j + 1, temp);
				}
			}
		}
	}

//	SELECTION SORT	//
	static void selectionSort(ArrayList<People> people)
	{
		int n = people.size();

		for (int i = 0; i < n - 1; i++) 
		{
			int minIndex = i;

			for (int j = i + 1; j < n; j++)
			{
				if (people.get(j).getId() < people.get(minIndex).getId())
				{
					minIndex = j;
				}
				People temp = people.get(i);
				people.set(i, people.get(minIndex));
				people.set(minIndex, temp);
			}
		}
	}

//	INSERTION SORT	//
	static void insertionSort(ArrayList<People> people)
	{
		int n = people.size();

		for (int i = 1; i < n; i++)
		{
			People key = people.get(i);
			int j = i - 1;

			while (j >= 0 && people.get(j).getId() > key.getId())
			{
				people.set(j + 1, people.get(j));
				j--;
			}
			people.set(j + 1, key);
		}
	}
}