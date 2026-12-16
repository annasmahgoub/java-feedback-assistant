# Sorting Lab: People Records

Write a menu-driven Java program that loads people from a CSV file and sorts them by ID using four algorithms you implement yourself.

## Input
`people.csv` has a header row `id,name,age,city,state` followed by 10 unsorted rows. IDs are unique integers. Skip the header.

## Required classes and methods
- `People.java`: private fields `int id`, `String name`, `int age`, `String city`, `String state`; a constructor taking all five; `int getId()`; and `toString()` showing all five fields.
- `Main.java`: stores records in an `ArrayList<People>` (no fixed arrays) and contains:
  - `static void mergeSort(ArrayList<People> people)`
  - `static void bubbleSort(ArrayList<People> people)`
  - `static void selectionSort(ArrayList<People> people)`
  - `static void insertionSort(ArrayList<People> people)`

Each sort reorders the list in place by `getId()`, smallest first, keeping each object's fields together. Do not use `Collections.sort`, `List.sort`, `Arrays.sort`, or streams. Merge sort may use temporary lists.

## Menu
1 Read Data, 2 Display Data, 3 Merge Sort, 4 Bubble Sort, 5 Selection Sort, 6 Insertion Sort, 7 Exit. Repeat the menu until 7.

- Read Data replaces the list (no duplicates on reload), prints the count, and shows a message instead of crashing if the file is missing.
- Display Data prints every record in current order, or asks the user to read data first if empty.
- Sorting an empty list prints a message. Each sort prints a confirmation such as "Sorted using Bubble Sort (ID ascending)".
- An invalid choice prints a message and shows the menu again.

## Expected result
After any sort, IDs run 101 to 110 with every name, age, city and state still matching its ID.
