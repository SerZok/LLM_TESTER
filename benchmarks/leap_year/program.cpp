#include <iostream>
#include <string>
using namespace std;

int main() {
    int year;
    cin >> year;
    int a = year % 4, b = year % 100, c = year % 400;
    bool leap = false;
    if (a == 0 && b != 0 || c == 0) leap = true;
    cout << (leap ? "YES" : "NO");
}
