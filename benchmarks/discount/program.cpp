#include <iostream>
using namespace std;
int main() {
    int amount, is_member;
    cin >> amount >> is_member;
    int discount;
    if (amount >= 500 && is_member == 1) discount = 30;
    else if (amount >= 500) discount = 20;
    else if (is_member == 1) discount = 10;
    else discount = 0;
    cout << discount << "\n";
}
