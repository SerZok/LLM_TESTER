#include <iostream>
#include <string>
using namespace std;

int main() {
    int income;
    cin >> income;
    int tax = 0;
    if (income > 5000) tax = 400 + (income - 5000) / 5;
    else if (income > 1000) tax = (income - 1000) / 10;
    cout << tax;
}
