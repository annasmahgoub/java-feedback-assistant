# Sorting Lab: People Records

Write a menu-driven Java program that loads people from a CSV file and sorts them by ID using four algorithms you implement yourself.

## Input
`people.csv` is provided. Read it from the folder the program runs in. It has a header row `id,name,age,city,state` followed by 10 unsorted rows. IDs are unique integers. Skip the header.

## Required classes and methods
- `People.java`: private fields `int id`, `String name`, `int age`, `String city`, `String state`; a constructor taking all five; `int getId()`; and `toString()` showing all five fields.
- `Main.java`: stores records in an `ArrayList<People>` (no fixed arrays) and contains:
  - `static void mergeSort(ArrayList<People> people)`
  - `static void bubbleSort(ArrayList<People> people)`
  - `static void selectionSort(ArrayList<People> people)`
  - `static void insertionSort(ArrayList<People> people)`

Each sort reorders the list in place by `getId()`, smallest first, keeping each object's fields together. Do not use `Collections.sort`, `List.sort`, `Arrays.sort`, or streams. Merge sort may use temporary lists.

## Menu
Show this menu, and show it again after each action until the user picks 7:

```
=== PEOPLE SORTER ===
1. Read Data
2. Display Data
3. Merge Sort
4. Bubble Sort
5. Selection Sort
6. Insertion Sort
7. Exit
Pick an option (1-7): 
```

- **Read Data** replaces the list (no duplicates on reload) and prints the count. If the file is missing, it shows a message instead of crashing.
  ```
  Read 10 people from people.csv.
  ```
- **Display Data** prints the record count, then every record in its current order, one per line:
  ```
  Showing 10 people:
  #207 Priya Nolan, age 27, Portland, OR
  ```
- **Each sort** sorts the list, then prints a confirmation naming the algorithm (Merge Sort, Bubble Sort, Selection Sort, or Insertion Sort):
  ```
  Merge Sort finished. People are now in ID order.
  ```
- **Choices 2 to 6 before any data is loaded** print the message below. The menu prints it, not the sort methods.
  ```
  There is no data yet. Choose 1 to read the file first.
  ```
- **An invalid choice** prints a message, and the menu is shown again:
  ```
  That is not a menu option. Enter a number from 1 to 7.
  ```
- **Exit** prints a message and ends the program:
  ```
  Goodbye, and thanks for using People Sorter.
  ```

Your output formatting may differ slightly from these examples, but the records, their order, and the program's behavior must match.

## Expected results
- Before sorting, the IDs are in file order: 207, 203, 210, 205, 201, 208, 202, 209, 206, 204.
- After any sort, the IDs run from 201 to 210, and every name, age, city, and state still matches its ID.
- There are exactly 10 records before and after sorting.

## Test sequence
Run the program once for each sort, entering these choices in order:

| Sort | Choices |
|---|---|
| Merge Sort | 1, 2, 3, 2, 7 |
| Bubble Sort | 1, 2, 4, 2, 7 |
| Selection Sort | 1, 2, 5, 2, 7 |
| Insertion Sort | 1, 2, 6, 2, 7 |

The first display should show the original order, and the second should show the sorted order.
