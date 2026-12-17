public class People 
{
	
	private int id;
	private String name;
	private int age;
	private String city;
	private String state;
	

	public People(int id, String name, int age, String city, String state) 
	{	
		this.id = id;
		this.name= name;
		this.age = age;
		this.city = city;
		this.state= state;
	}

//---------
	public int getId()
	{
		return id;
	}
 
	public String getName()
	{
		return name;
	}
 
	public int getAge()
	{
		return age;
	}
 
	public String getCity()
	{
		return city;
	}
 
	public String getState()
	{
		return state;
	}
	
//---------
	@Override
	public String toString() 
	{
		return "#" + id + " " + name + ", age " + age + ", " + city + ", " + state;
	}
	
	
}
