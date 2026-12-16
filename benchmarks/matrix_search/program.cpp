#include <iostream>
#include <string>
using namespace std;

int main() {
    int rows, cols, key, count = 0;
    cin >> rows >> cols >> key;
    for (int i = 0; i < rows; i++) {
        for (int j = 0; j < cols; j++) {
            int x;
            if (!(cin >> x)) break;
            if (x == key) count++;
        }
    }
    cout << count;
}
