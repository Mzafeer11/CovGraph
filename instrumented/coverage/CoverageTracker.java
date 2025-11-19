package coverage;

import java.io.FileWriter;
import java.io.IOException;
import java.util.HashSet;
import java.util.Set;

public class CoverageTracker {
    private static Set<String> coveredNodes = new HashSet<>();
    private static String outputFile = "coverage_data/coverage_output.txt";
    
    public static void recordNode(String nodeId) {
        coveredNodes.add(nodeId);
    }
    
    public static void setOutputFile(String file) {
        outputFile = file;
    }
    
    public static void writeCoverage() {
        try (FileWriter writer = new FileWriter(outputFile)) {
            for (String node : coveredNodes) {
                writer.write(node + "\n");
            }
            System.out.println("Coverage data written to: " + outputFile);
        } catch (IOException e) {
            e.printStackTrace();
        }
    }
    
    public static void reset() {
        coveredNodes.clear();
    }
    
    static {
        Runtime.getRuntime().addShutdownHook(new Thread(() -> {
            writeCoverage();
        }));
    }
}
