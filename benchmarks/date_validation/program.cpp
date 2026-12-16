#include <iostream>
#include <string>
using namespace std;

int main() {
    int year, month, day;
    cin >> year >> month >> day;
    int days[] = {0,31,28,31,30,31,30,31,31,30,31,30,31};
    int limit = days[month];
    if (month == 2) {
        if (year % 400 == 0 || (year % 4 == 0 && year % 100 != 0)) limit++;
    }
    if (day <= limit) cout << "YES";
    else cout << "NO";
}
