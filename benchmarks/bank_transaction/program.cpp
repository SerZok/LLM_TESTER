#include <iostream>
#include <string>
using namespace std;

int main() {
    int balance, amount, limit;
    cin >> balance >> amount >> limit;
    if (amount <= balance && amount <= limit) cout << balance - amount;
    else cout << "DENIED";
}
